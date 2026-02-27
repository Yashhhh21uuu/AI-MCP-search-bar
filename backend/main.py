from fastapi import FastAPI
from backend.schemas import SearchQuery, PrioritizeRequest
from backend.query_parser import parse_query
from backend.mcp_client import call_list_tasks
from backend.ai_prioritizer import get_prioritizer


app = FastAPI(title="Taskity AI Search MCP Client")
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/ai/search")
def ai_search(payload: SearchQuery):
    filters = parse_query(payload.query, current_user="me", use_ai=True)
    
    # Debug logging
    print(f"[DEBUG] Query: {payload.query}")
    print(f"[DEBUG] Extracted filters: {filters}")

    result = call_list_tasks(
        #auth_token=payload.authToken,
        filters=filters,
        project_id=payload.project_id if payload.project_id else 1,
        page=payload.page,
        page_size=payload.page_size,
    )
    
    print(f"[DEBUG] Tasks before filtering: {len(result.get('tasks', []))}")

    # Apply client-side filtering (in case MCP server doesn't filter properly)
    tasks = result.get("tasks", [])
    if tasks:
        # Filter by assigned_by if specified
        if filters.get("assigned_by"):
            assigned_by_name = filters["assigned_by"].lower()
            original_count = len(tasks)
            tasks = [
                task for task in tasks
                if task.get("name", "").lower() == assigned_by_name or
                   task.get("by_user_name", "").lower() == assigned_by_name or
                   str(task.get("by_user_id", "")).lower() == assigned_by_name.lower()
            ]
            print(f"[DEBUG] Filtered by assigned_by='{assigned_by_name}': {original_count} -> {len(tasks)} tasks")
        
        # Filter by assigned_to if specified
        if filters.get("assigned_to"):
            assigned_to_name = filters["assigned_to"].lower()
            tasks = [
                task for task in tasks
                if task.get("to_user_name", "").lower() == assigned_to_name or
                   str(task.get("to_user_id", "")).lower() == assigned_to_name.lower()
            ]
        
        # Filter by pod if specified
        if filters.get("pod"):
            pod_type = filters["pod"]
            if pod_type == "public":
                tasks = [task for task in tasks if task.get("is_self") != 2]
            elif pod_type == "self":
                tasks = [task for task in tasks if task.get("is_self") == 2]
        
        # Apply AI prioritization to filtered results
        if tasks:
            try:
                prioritizer = get_prioritizer()
                prioritized_tasks = prioritizer.prioritize_tasks(
                    tasks=tasks,
                    user_context=None,
                    query=payload.query
                )
                result["tasks"] = prioritized_tasks
                result["ai_prioritized"] = True
            except Exception as e:
                print(f"AI prioritization failed: {e}")
                result["tasks"] = tasks
                result["ai_prioritized"] = False
        else:
            result["tasks"] = []
            result["ai_prioritized"] = False
    else:
        result["ai_prioritized"] = False

    return {
        "query": payload.query,
        "filters_used": filters,
        "results": result,
    }


@app.post("/ai/prioritize")
def prioritize_tasks(payload: PrioritizeRequest):
    """
    Dedicated endpoint for AI-based task prioritization.
    Takes a list of tasks and returns them sorted by AI-calculated priority.
    """
    prioritizer = get_prioritizer()
    
    prioritized_tasks = prioritizer.prioritize_tasks(
        tasks=payload.tasks,
        user_context=payload.user_context,
        query=payload.query
    )
    
    return {
        "prioritized_tasks": prioritized_tasks,
        "total": len(prioritized_tasks),
        "ai_enabled": prioritizer.client is not None,
    }
