HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}


def object_value(value):
    return value if isinstance(value, dict) else {}


def resolve_ref(spec, value):
    """Resolve local JSON pointers without fetching anything from the network."""
    seen = set()
    value = object_value(value)
    while "$ref" in value:
        ref = value["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/") or ref in seen:
            return {}
        seen.add(ref)
        value = spec
        for part in ref[2:].split("/"):
            value = object_value(value).get(part.replace("~1", "/").replace("~0", "~"))
        value = object_value(value)
    return value


def audit_openapi_spec(spec: dict) -> dict:
    """Score common API conventions and tolerate malformed nested input."""
    paths = object_value(spec.get("paths"))
    has_operations = False
    has_error_responses = False
    get_request_bodies = []
    for path, raw_item in paths.items():
        if not path.startswith("/"):
            continue
        for method, details in resolve_ref(spec, raw_item).items():
            if method not in HTTP_METHODS or not isinstance(details, dict):
                continue
            has_operations = True
            responses = object_value(details.get("responses"))
            has_error_responses |= any(
                str(code).upper() == "4XX" or (len(str(code)) == 3 and str(code).startswith("4") and str(code).isdigit())
                for code in responses
            )
            if method == "get" and "requestBody" in details:
                get_request_bodies.append(path)

    rules = [
        ("API Maturity", bool(object_value(spec.get("info")).get("version")), 15,
         "Add the API version to the info object."),
        ("Completeness", has_operations, 20,
         "Document the API endpoints in the paths object."),
        ("Error Handling", has_error_responses, 20, "Document an explicit 4xx client error response."),
        ("REST Conventions", not get_request_bodies, 15,
         f"Use query parameters instead of a GET request body on {', '.join(get_request_bodies)}."),
    ]
    return {
        "score": 100 - sum(weight for _, passed, weight, _ in rules if not passed),
        "details": [{"category": category, "issue": issue} for category, passed, _, issue in rules if not passed],
    }
