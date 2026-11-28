"""Only composition connects SDK profiles, concrete infrastructure and use cases."""

import json
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256

from fednow_iso20022.domain.models import Limits
from fednow_iso20022.profiles.generic import generic_profile

from .adapters.memory import MemoryOwner, MonotonicClock
from .adapters.process import ProcessPool
from .application.commands import Commands
from .application.queries import Queries
from .domain.model import SCENARIOS, VERSION, Quotas, View, Work

# Source identity pins the small exercise mapping without copying the external code list.
CODE_SOURCE_SHA256 = "c0c045e7f73434a30dcc064c41f5b34249f0e3e90f94d9a6931235b4aa915560"


def compose(*, development_no_memory_cap=False, pool=None, clock=None, quotas=Quotas()):
    profiles = tuple(generic_profile(m) for m in ("pacs.008.001.08", "pacs.002.001.10"))
    family_digest = sha256("".join(p.digest for p in profiles).encode()).hexdigest()
    policy_digest = sha256(
        (
            VERSION
            + Limits().digest
            + CODE_SOURCE_SHA256
            + json.dumps(asdict(quotas), sort_keys=True)
        ).encode()
    ).hexdigest()
    owner = MemoryOwner()
    pool = (
        pool
        if pool is not None
        else ProcessPool(development_no_memory_cap=development_no_memory_cap)
    )
    commands = Commands(
        owner, pool, clock or MonotonicClock(), profiles, family_digest, policy_digest, quotas
    )
    owner.state.capabilities = View.of(
        {
            "version": VERSION,
            "profile_digest": family_digest,
            "policy_digest": policy_digest,
            "message_profiles": [p.digest for p in profiles],
            "roles": ["sender_under_test", "receiver_under_test"],
            "scenarios": SCENARIOS,
            "supported_statuses": ["ACCP", "RJCT"],
            "status_source_sha256": CODE_SOURCE_SHA256,
            "fednow_conformance": False,
            "settlement": False,
            "signatures": False,
            "memory_cap": getattr(pool, "memory_bytes", None),
            "persistence": False,
            "quotas": asdict(quotas),
        },
    )
    queries = Queries(owner)
    return commands, queries


async def install_profiles(commands, profiles):
    """Administrator-only composition hook; never exposed through HTTP.

    Caller supplies provenance-approved snapshots (e.g. from SnapshotStore).
    Child checks compile and build both message types before atomic publication.
    Existing sessions retain their original tuple. Last successful install wins.
    """
    if type(profiles) is not tuple or len(profiles) != 2:
        raise ValueError("Two immutable profiles required")
    cancel = commands.pool.cancellation()
    now = datetime(2026, 11, 21, tzinfo=timezone.utc)
    transfer = await commands.pool.execute(
        Work("generate", b"", profiles, now, "profile-probe", ""), cancel
    )
    if transfer.code != "valid":
        raise ValueError("Profile installation validation failed")
    status = await commands.pool.execute(
        Work("sender", transfer.xml, profiles, now, "profile-status", "ACCP"), cancel
    )
    if status.code != "valid":
        raise ValueError("Profile installation validation failed")
    digest = sha256("".join(p.digest for p in profiles).encode()).hexdigest()
    async with commands.owner.transaction() as state:
        if state.stopping:
            raise ValueError("Simulator is stopping")
        commands.profiles, commands.profile_digest = profiles, digest
        caps = json.loads(state.capabilities.data)
        caps.update(profile_digest=digest, message_profiles=[p.digest for p in profiles])
        state.capabilities = View.of(caps)
