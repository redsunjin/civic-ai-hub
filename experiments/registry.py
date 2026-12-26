"""Offline policy experiment. No identity service, storage or execution authority."""

from dataclasses import dataclass
from hashlib import sha256
import json

from civic.contract import ROOT, catalog, read_fixture

# Synthetic actors only. Input never comes from GitHub or the public form.
CREATOR = "author"
ROLES = {"checks": "ci", "citizen": "reader", "technical": "reviewer", "decide": "operator"}


def snapshot():
    meta = catalog()
    blocked, _ = read_fixture(meta)
    if blocked:
        raise ValueError(blocked)
    files = ("contexts/youth-learning.json", "civic/agent.py", "civic/__init__.py", "civic/contract.py", "civic/server.py", "civic/run.py",
             "pyproject.toml", "uv.lock")
    hashes = {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in files}
    # The catalog already contains the validated fixture and schema hashes.
    return sha256(json.dumps([meta, hashes], sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class Entry:
    revision: str
    action: str
    actor: str
    reason: str
    expires_day: int | None = None


@dataclass(frozen=True)
class Trial:
    state: str
    recommendations: int
    note: str


def simulate(revision, history, day):
    """Replay an ordered mock record as of a synthetic day. Never modifies the catalog."""
    votes, completed = set(), set()
    note, until, held = "", None, False
    for e in history:
        if e.revision != revision or not e.reason.strip() or not e.actor.strip():
            continue
        if e.action == "recommend":
            if e.actor != CREATOR:
                votes.add(e.actor)
        elif e.action == "suggest":
            note = e.reason  # Plain text proposal only, never parsed or published.
        elif e.action == "withdraw" and e.actor == ROLES["decide"]:
            return Trial("withdraw", len(votes), note)
        elif e.action == "hold" and e.actor == ROLES["decide"]:
            held = True
        elif e.actor != CREATOR and ROLES.get(e.action) == e.actor:
            if e.action == "decide":
                if completed == {"checks", "citizen", "technical"} and until is None:
                    until = e.expires_day
            else:
                completed.add(e.action)
    if held:
        return Trial("hold", len(votes), note)
    state = "community" if until is None else ("expired" if day >= until else "mock-approved")
    return Trial(state, len(votes), note)


def service_revision(key):
    """Scope mock reviews to a service, its documented terms and its adapters."""
    from civic.services import candidates

    row = next((item for item in candidates() if item["key"] == key), None)
    if row is None:
        raise ValueError("unknown service")
    files = ("docs/service-access.md", "civic/services.py", "experiments/service_replay.py",
             "experiments/market_probe.py", "experiments/registry.py")
    hashes = {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in files}
    return sha256(json.dumps([row, hashes, snapshot()], sort_keys=True).encode()).hexdigest()
