from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class SearchQuery(BaseModel):
    query: str
    #authToken: str
    project_id: Optional[int] = None
    page: Optional[int] = None
    page_size: Optional[int] = None


class ParsedFilters(BaseModel):
    priority_labels: List[str] = []
    assigned_to: Optional[str] = None
    assigned_by: Optional[str] = None
    due: Optional[str] = None
    pod: Optional[str] = None
    only_overdue: bool = False
    urgency_level: Optional[str] = None
    time_sensitivity: bool = False


class PrioritizeRequest(BaseModel):
    tasks: List[Dict[str, Any]]
    user_context: Optional[str] = None
    query: Optional[str] = None
