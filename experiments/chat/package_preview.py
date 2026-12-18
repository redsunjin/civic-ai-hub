"""Stage the exact Vercel preview sources, without deployment state or credentials."""
import json
from pathlib import Path
from shutil import copyfile
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "public/index.html": "experiments/chat/index.inc",
    "public/chat.js": "experiments/chat/chat.js",
    "api/chat.py": "experiments/chat/endpoint.py",
}
for name in ("experiments/chat/service.py", "pyproject.toml", "uv.lock", "catalog.json",
             "civic/__init__.py", "civic/run.py", "civic/server.py", "civic/contract.py",
             "fixtures/busan.json", "schemas/input.json", "schemas/output.json"):
    SOURCES[name] = name


def stage(out):
    out.mkdir(exist_ok=False)
    for dest, source in SOURCES.items():
        (out / dest).parent.mkdir(parents=True, exist_ok=True)
        copyfile(ROOT / source, out / dest)
    config = {"functions": {"api/chat.py": {
        "includeFiles": "{civic/**,experiments/chat/service.py,fixtures/busan.json,schemas/*.json,catalog.json}",
        "maxDuration": 85,
    }}, "headers": [{"source": "/(.*)", "headers": [
        {"key": "Cache-Control", "value": "no-store"},
        {"key": "X-Frame-Options", "value": "DENY"},
        {"key": "X-Content-Type-Options", "value": "nosniff"},
    ]}]}
    (out / "vercel.json").write_text(json.dumps(config))


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
