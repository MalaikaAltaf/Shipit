import random

# A mock template bank for our rule-based PM engine
TICKETS = [
    {
        "scenario": "products-filter",
        "title": "Add filtering to the Products API",
        "description": "Users are complaining they can't find products easily. We need a way to filter the GET /products endpoint by category and price.",
        "hidden_criteria": {"must_have_pagination": True, "price_filter_inclusive": True},
        "difficulty": "junior",
        "qa_knowledge_base": {
            ("pagination", "paginate", "page", "limit", "offset"): "Yes. Use page and page_size query parameters. Apply the filters before paginating the results.",
            ("bound", "inclusive", "price", "min_price", "max_price"): "Use min_price and max_price with inclusive bounds. Reject a range where min_price exceeds max_price.",
            ("category", "categories"): "Use an optional category query parameter. Combine it with price filters when both are present.",
            ("sort", "order"): "Sorting is outside this ticket. Keep the existing result order.",
            ("auth", "public"): "The endpoint is public.",
        }
    },
    {
        "scenario": "registration-timeout",
        "title": "Fix the user registration timeout",
        "description": "Sometimes the /register endpoint times out. Customers are getting angry. Fix it.",
        "hidden_criteria": {"move_email_to_background": True},
        "difficulty": "mid",
        "qa_knowledge_base": {
            ("email", "welcome"): "We send welcome email synchronously. Move delivery into a background task and return 201 once the account is created.",
            ("queue", "background", "async"): "Use a background task. A slow email provider should leave the registration response unchanged.",
            ("database", "duplicate", "existing"): "A duplicate email should still return 409 and skip scheduling a welcome email.",
        }
    }
]

def generate_new_ticket(scenario=None):
    """Selects a random ticket template and returns it."""
    template = next((ticket for ticket in TICKETS if ticket["scenario"] == scenario), None)
    if scenario and template is None:
        raise ValueError("Unknown ticket scenario")
    if template is None:
        template = random.choice(TICKETS)
    return {
        "title": template["title"],
        "description": template["description"],
        "hidden_criteria": {**template["hidden_criteria"], "rubric": f'{template["scenario"]}:1'},
        "difficulty": template["difficulty"]
    }

def answer_clarifying_question(ticket_title: str, question: str) -> str:
    """Uses keyword matching to answer a student's clarifying question."""
    # Find the corresponding template (in a real app, you'd store the template ID in the DB)
    template = next((t for t in TICKETS if t["title"] == ticket_title), None)
    
    if not template:
        return "I'm not sure which ticket you're talking about."
    
    question_lower = question.lower()
    
    # Simple keyword matching against the knowledge base
    answers = [
        answer for keywords, answer in template["qa_knowledge_base"].items()
        if any(keyword in question_lower for keyword in keywords)
    ]
    if answers:
        return " ".join(answers)
            
    # Fallback response
    return "I'm not completely sure about that. Use your best judgment or check with the senior engineers."
