import re
from .ai_prioritizer import get_prioritizer


def parse_query(query: str, current_user: str, use_ai: bool = True):
    """
    Parse natural language query into structured filters using AI.
    
    Uses AI to intelligently extract:
    - Priority levels (low, medium, high, urgent)
    - Assigned by/to (person names)
    - Due dates (today, tomorrow, this week)
    
    - Pod types (public, self)
    - Overdue status
    - Urgency and time sensitivity
    
    Falls back to keyword matching if AI is unavailable.
    """
    # Use AI-based comprehensive filter extraction
    if use_ai:
        try:
            prioritizer = get_prioritizer()
            filters = prioritizer.extract_filters_from_query(query, current_user)
            return filters
        except Exception as e:
            print(f"AI filter extraction failed, falling back to keyword matching: {e}")
    
    # Fallback: Keyword-based extraction
    q = query.lower()
    
    filters = {
        "priority_labels": [],
        "assigned_to": None,
        "assigned_by": None,
        "due": None,
        "pod": None,
        "only_overdue": False,
        "urgency_level": None,
        "time_sensitivity": False,
    }
    
    # Priority
    for p in ["low", "medium", "high", "urgent"]:
        if p in q:
            filters["priority_labels"].append(p)
    
    # Assigned to me
    if "assigned to me" in q or "my tasks" in q:
        filters["assigned_to"] = current_user
    
    # Assigned by X - handle multiple patterns
    # Pattern: "tasks by X" or "by X" (most common)
    if " by " in q:
        parts = q.split(" by ")
        if len(parts) > 1:
            after_by = parts[-1].strip()
            name = after_by.split()[0] if after_by.split() else None
            if name and name.lower() not in ["me", "my", "myself", "public", "self"]:
                filters["assigned_by"] = name
    
    # Pattern: "assigned by X"
    if "assigned by" in q:
        parts = q.split("assigned by")
        if len(parts) > 1:
            name = parts[-1].strip().split()[0]
            if name and name.lower() not in ["me", "my", "myself"]:
                filters["assigned_by"] = name
    
    # Pattern: "tasks from X" or "from X"
    if "tasks from" in q or ("from" in q and "tasks" in q):
        parts = q.split("from")
        if len(parts) > 1:
            after_from = parts[-1].strip()
            name = after_from.split()[0] if after_from.split() else None
            if name and name.lower() not in ["me", "my", "public", "self"]:
                filters["assigned_by"] = name
    
    # Pattern: "X's tasks" (possessive)
    possessive_match = re.search(r"(\w+)'s tasks", q)
    if possessive_match:
        name = possessive_match.group(1)
        if name and name.lower() not in ["my", "me"]:
            filters["assigned_by"] = name
    
    # Date logic
    if "today" in q:
        filters["due"] = "today"
    elif "tomorrow" in q:
        filters["due"] = "tomorrow"
    elif "this week" in q or ("week" in q and "this" in q):
        filters["due"] = "week"
    
    # Overdue
    if "overdue" in q:
        filters["only_overdue"] = True
    
    # Pod - improved detection
    if "public pod" in q or (q.count("public") > 0 and "pod" in q):
        filters["pod"] = "public"
    elif "self pod" in q or ("self" in q and "pod" in q and "public" not in q):
        filters["pod"] = "self"
    
    return filters
