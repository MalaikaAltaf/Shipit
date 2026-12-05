"""Versioned checks for the documented contract of each scenario."""

from engine.api_auditor import object_value, resolve_ref


def check(criterion, label, passed, evidence, next_step):
    return {
        "id": criterion, "label": label, "status": "pass" if passed else "fail",
        "evidence": evidence, "next_step": None if passed else next_step,
    }


def products_contract(spec, criteria):
    path = resolve_ref(spec, object_value(spec.get("paths")).get("/products"))
    operation_exists = isinstance(path.get("get"), dict)
    operation = object_value(path.get("get"))
    parameters = {}
    for scope in (path, operation) if operation_exists else ():
        entries = scope.get("parameters")
        if isinstance(entries, list):
            for entry in entries:
                parameter = resolve_ref(spec, entry)
                name = parameter.get("name")
                if parameter.get("in") == "query" and isinstance(name, str):
                    parameters[name] = parameter

    def query_check(criterion, label, expected):
        def schema_types(parameter):
            schema = resolve_ref(spec, parameter.get("schema"))
            alternatives = schema.get("anyOf", schema.get("oneOf", [schema]))
            if not isinstance(alternatives, list):
                return set()
            types = set()
            for alternative in alternatives:
                declared = resolve_ref(spec, alternative).get("type")
                for value in declared if isinstance(declared, list) else [declared]:
                    if isinstance(value, str) and value != "null":
                        types.add(value)
            return types

        valid = []
        for name, types in expected.items():
            parameter = parameters.get(name, {})
            documented_types = schema_types(parameter)
            if documented_types and documented_types <= types and parameter.get("required") is not True:
                valid.append(name)
        missing = [
            "{} ({})".format(name, " or ".join(sorted(types)))
            for name, types in expected.items() if name not in valid
        ]
        return check(
            criterion, label, not missing,
            f"Optional query parameters with the expected types: {', '.join(valid) or 'none'}.",
            f"Document optional query parameters on GET /products: {', '.join(missing)}.",
        )

    checks = [
        check("products-route", "Products endpoint", operation_exists,
              "Found GET /products." if operation_exists else "GET /products is missing.",
              "Add GET /products to the OpenAPI paths."),
        query_check("category", "Category filter", {"category": {"string"}}),
        query_check("price", "Price filters", {"min_price": {"number", "integer"}, "max_price": {"number", "integer"}}),
    ]
    if criteria.get("must_have_pagination", True):
        checks.append(query_check(
            "pagination", "Pagination", {"page": {"integer"}, "page_size": {"integer"}},
        ))
    if criteria.get("price_filter_inclusive", True):
        checks.append({
            "id": "inclusive-prices", "label": "Inclusive price boundaries", "status": "local",
            "evidence": "Runtime behavior is covered by the starter repo tests.",
            "next_step": "Run the local tests to verify that products priced exactly at each boundary are included.",
        })
    return checks


def registration_contract(spec, criteria):
    path = resolve_ref(spec, object_value(spec.get("paths")).get("/register"))
    operation = object_value(path.get("post"))
    responses = object_value(operation.get("responses"))
    checks = [
        check("register-route", "Registration endpoint", isinstance(path.get("post"), dict),
              "Found POST /register." if isinstance(path.get("post"), dict) else "POST /register is missing.",
              "Add POST /register to the OpenAPI paths."),
    ]
    for status, label in (("201", "Account created"), ("409", "Duplicate email")):
        present = isinstance(responses.get(status), dict)
        checks.append(check(
            f"registration-{status}", label, present,
            f"Response {status} is {'documented' if present else 'missing'}.",
            f"Document the {status} response on POST /register.",
        ))
    if criteria.get("move_email_to_background", True):
        checks.append({
            "id": "background-email", "label": "Welcome email runs in the background", "status": "local",
            "evidence": "The OpenAPI contract does not establish when email is sent.",
            "next_step": "Check locally that registration returns 201 before email delivery finishes and duplicate registrations schedule no email.",
        })
    return checks


RUBRICS = {"products-filter:1": products_contract, "registration-timeout:1": registration_contract}
LEGACY_RUBRICS = {
    "Add filtering to the Products API": "products-filter:1",
    "Fix the user registration timeout": "registration-timeout:1",
}


def grade_contract(title, criteria, spec):
    version = criteria.get("rubric") or LEGACY_RUBRICS.get(title)
    if version not in RUBRICS:
        return None
    checks = RUBRICS[version](spec, criteria)
    scored = [result for result in checks if result["status"] != "local"]
    score = round(100 * sum(result["status"] == "pass" for result in scored) / len(scored))
    return score, {"rubric_version": version, "checks": checks}
