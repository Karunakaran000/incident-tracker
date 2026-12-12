"""Role -> permission matrix. The single source of truth for RBAC."""
ADMIN, ENGINEER, VIEWER = "admin", "engineer", "viewer"
ROLES = (ADMIN, ENGINEER, VIEWER)

INCIDENT_READ = "incident:read"
INCIDENT_WRITE = "incident:write"
DASHBOARD_READ = "dashboard:read"
USER_MANAGE = "user:manage"

_VIEWER = frozenset({INCIDENT_READ, DASHBOARD_READ})
_ENGINEER = _VIEWER | {INCIDENT_WRITE}
_ADMIN = _ENGINEER | {USER_MANAGE}

PERMISSIONS = {VIEWER: _VIEWER, ENGINEER: _ENGINEER, ADMIN: _ADMIN}


def permissions_for(role: str) -> frozenset:
    return PERMISSIONS.get(role, frozenset())  # unknown role => no access


def has_permission(role: str, permission: str) -> bool:
    return permission in permissions_for(role)
