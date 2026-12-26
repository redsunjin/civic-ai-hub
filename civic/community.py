"""Read public proposals. Loading a proposal never grants execution rights."""
from hashlib import sha256
import json
import re

from .contract import ROOT, catalog, read_fixture

KINDS = ("context", "mcp", "skill")
FIELDS = {"kind", "id", "version", "status", "scope", "withdrawn", "purpose",
          "rules", "permissions", "example", "expected"}


def validate(item):
    if (type(item) is not dict or set(item) != FIELDS or item["kind"] not in KINDS
            or item["status"] != "Community" or type(item["withdrawn"]) is not bool
            or item["scope"] != "local-synthetic-only"
            or not isinstance(item["rules"], list) or not item["rules"]
            or not all(isinstance(s, str) and 0 < len(s.strip()) <= 300 for s in
                       [item["id"], item["version"], item["purpose"], item["example"],
                        item["expected"], *item["rules"]])
            or not re.fullmatch("[a-z][a-z0-9-]{1,63}", item["id"])
            or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:\.dev[0-9]+)?", item["version"])):
        raise ValueError("invalid proposal")
    expected = ["read:bundled-synthetic-fixture"] if item["kind"] == "mcp" else []
    if item["permissions"] != expected:
        raise ValueError("unsupported permission")


def revision(item):
    validate(item)
    parts = [item]
    if item["kind"] == "mcp":
        meta = catalog()
        if item["id"] == meta["id"]:
            if (meta["version"] != item["version"] or meta["permissions"] != item["permissions"]
                    or (not item["withdrawn"] and read_fixture(meta)[0])):
                raise ValueError("catalog mismatch")
            parts.append(meta)
            for name in ("civic/__init__.py", "civic/contract.py", "civic/server.py",
                         "civic/run.py", "pyproject.toml", "uv.lock"):
                parts.append(sha256((ROOT / name).read_bytes()).hexdigest())
    return sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def inventory():
    cards = {}
    root = ROOT / "community"
    for path in sorted(root.rglob("*.json")):
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("unexpected link")
        item = json.loads(path.read_bytes())
        validate(item)
        key = (item["kind"], item["id"])
        if key in cards or path != root / key[0] / (key[1] + ".json"):
            raise ValueError("unexpected path")
        cards[key] = item
    return cards


if __name__ == "__main__":
    for item in inventory().values():
        print(item["kind"], item["id"], item["version"],
              "철회" if item["withdrawn"] else "Community", revision(item))
