import requests
import uuid
import sys

MCP_URL = "your url"

def mcp_request(method: str, params: dict, session_id=None):
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": method,
        "params": params,
    }

    headers = {
        "Content-Type": "application/json",
        # MUST include both
        "Accept": "application/json, text/event-stream",
        # protocol header optional; server has a default, but it's fine to set:
        "mcp-protocol-version": "2025-03-26",
    }

    if session_id:
        headers["mcp-session-id"] = session_id

    resp = requests.post(MCP_URL, json=payload, headers=headers, timeout=10)
    print(resp, "response")
    resp.raise_for_status()
    return resp

if __name__ == "__main__":
    # 1) initialize
    init_resp = mcp_request(
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {
                "name": "python-test-client",
                "version": "0.1.0",
            },
        },
    )
    session_id = init_resp.headers.get("mcp-session-id")
    print("init:", init_resp.json())
    print("session_id:", session_id)

    # 2) tools/list
    resp = mcp_request("tools/list", params={}, session_id=session_id)
    print("tools/list:", resp.json())

    # 3) tools/call → listTasks
    resp = mcp_request(
        "tools/call",
        {
            "name": "listTasks",
            "arguments": {
                "authToken": "your token",
            },
        },
        session_id=session_id,
    )
    print("listTasks:", resp.json())