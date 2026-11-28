"""Pure project conventions; no FedNow timers, finality or settlement semantics."""

DEADLINE_SECONDS = 30
DEADLINE_PRIORITY = 0
RESPONSE_PRIORITY = 1


def response_delay(scenario):
    return {"accepted": 0, "rejected": 0, "delayed": 5, "lost": None, "deadline": 30}[scenario]


def response_outcome(status):
    return {"ACCP": "accepted", "RJCT": "rejected"}[status]
