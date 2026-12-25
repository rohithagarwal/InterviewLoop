# MCP Tool Authorization

- **Concept:** Least-privilege separation between read-only discovery tools and approval-gated write tools.
- **Implementation:** [`backend/app/security/permissions.py`](../../backend/app/security/permissions.py) (`TOOL_PERMISSIONS`, `check_tool_permission`) and [`backend/app/mcp/server.py`](../../backend/app/mcp/server.py) (`ReadOnlyMCPToolbox`, `FullMCPToolbox`).
- **Failure Behaviour:** Raises `PermissionError` for unknown tools, unauthorized roles, or write tools invoked on `ReadOnlyMCPToolbox`.
- **Tests:** `test_authorization_and_readonly_mcp_boundaries`, `test_06_skill_registration_and_mcp_validation`.
