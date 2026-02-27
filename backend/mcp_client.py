import uuid
import json
import requests

# Handle both relative import (when used as module) and direct import (when run standalone)
try:
    from .config import MCP_URL, MCP_PROTOCOL_VERSION, TASKITY_AUTH_TOKEN
except ImportError:
    # If relative import fails, try absolute import
    import sys
    import os
    # Add parent directory to path
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from backend.config import MCP_URL, MCP_PROTOCOL_VERSION, TASKITY_AUTH_TOKEN


# -----------------------
# MCP LOW LEVEL CALL
# -----------------------
def mcp_call(method: str, params: dict, session_id: str | None = None):
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": method,
        "params": params,
    }

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "mcp-protocol-version": MCP_PROTOCOL_VERSION,
    }

    if session_id:
        headers["mcp-session-id"] = session_id

    resp = requests.post(MCP_URL, json=payload, headers=headers, timeout=15)
    resp.raise_for_status()
    return resp


# -----------------------
# MCP SESSION
# -----------------------
def init_session():
    resp = mcp_call(
        "initialize",
        {
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {
                "name": "taskity-ai-search-client",
                "version": "1.0.0",
            },
        },
    )
    return resp.headers.get("mcp-session-id")


# -----------------------
# SEARCH WITH ALL FILTERS
# -----------------------
def call_list_tasks(
    filters: dict,
    page: int | None = None,
    page_size: int | None = None,
    project_id: int = 1,
):
    """
    Call MCP server to list tasks with comprehensive filters.
    Passes all extracted filters to the server.
    """
    session_id = init_session()

    # Build arguments with all available filters
    arguments = {
        "authToken": TASKITY_AUTH_TOKEN,   # ✅ MUST match server
        "project_id": project_id,
    }
    
    # Priority (required by current MCP tool)
    priority = filters.get("priority_labels", [])
    if priority:
        arguments["priority"] = priority[0]  # Use first priority if multiple
    else:
        arguments["priority"] = "high"  # Default
    
    # Add all other filters if they exist (server may support them)
    if filters.get("assigned_by"):
        arguments["assigned_by"] = filters["assigned_by"]
    
    if filters.get("assigned_to"):
        arguments["assigned_to"] = filters["assigned_to"]
    
    if filters.get("due"):
        arguments["due"] = filters["due"]
    
    if filters.get("pod"):
        arguments["pod"] = filters["pod"]
    
    if filters.get("only_overdue"):
        arguments["only_overdue"] = filters["only_overdue"]
    
    if page is not None:
        arguments["page"] = page
    if page_size is not None:
        arguments["page_size"] = page_size

    resp = mcp_call(
        "tools/call",
        {
            "name": "listTopPriority",      # ✅ allowed tool (may support more filters)
            "arguments": arguments,
        },
        session_id=session_id,
    )

    raw = resp.json()

    # MCP server returns JSON as STRING
    text_data = raw["result"]["content"][0]["text"]
    data = json.loads(text_data)

    if isinstance(data, list):
        tasks = data
        total = len(data)
    else:
        tasks = data.get("data", [])
        total = data.get("count", len(tasks))

    return {
        "filters_applied": filters,
        "priority_used": arguments.get("priority"),
        "tasks": tasks,
        "total": total,
    }


# -----------------------
# TEST/DEMO
# -----------------------
if __name__ == "__main__":
    print("Testing MCP Client...")
    print(f"MCP_URL: {MCP_URL}")
    print(f"TASKITY_AUTH_TOKEN loaded: {bool(TASKITY_AUTH_TOKEN)}\n")
    
    # Test with sample filters
    test_filters = {
        "priority_labels": ["high"],
        "assigned_by": None,
        "assigned_to": None,
        "due": None,
        "pod": None,
        "only_overdue": False,
    }
    
    try:
        print("Calling list_tasks with filters:", test_filters)
        result = call_list_tasks(filters=test_filters, page=1, page_size=10, project_id=1)
        print(f"\nSuccess! Retrieved {result['total']} tasks")
        print(f"Priority used: {result['priority_used']}")
        print(f"Filters applied: {result['filters_applied']}")
        if result['tasks']:
            print(f"\nFirst task sample:")
            print(json.dumps(result['tasks'][0], indent=2))
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

