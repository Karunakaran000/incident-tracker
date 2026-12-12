# Allowed status transitions (the "workflow")
TRANSITIONS = {
    "open": ["acknowledged", "in_progress"],
    "acknowledged": ["in_progress", "resolved"],
    "in_progress": ["resolved"],
    "resolved": ["closed", "in_progress"],  # in_progress = reopen
    "closed": [],
}
OPEN_STATES = ["open", "acknowledged", "in_progress"]

# SLA: minutes allowed until resolution, by severity
SLA_MINUTES = {"P1": 60, "P2": 240, "P3": 1440, "P4": 4320}


def can_transition(current: str, target: str) -> bool:
    return target in TRANSITIONS.get(current, [])
