"""Offline chat tool-call replay. Only the local synthetic connector can run."""
import json

from civic.contract import INPUT_CHECK, TOOL
from civic.run import query

SUPPORTED = {"solar-api", "clova"}


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate argument")
    return obj


def parse_call(service, message, selected):
    """Compare a single simulated model request against a user-selected query."""
    if not isinstance(service, str) or service not in SUPPORTED:
        raise ValueError("unsupported service")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ValueError("unexpected role")
    calls = message.get("tool_calls")
    if not isinstance(calls, list) or len(calls) != 1:
        raise ValueError("expected one request")
    call = calls[0]
    if not isinstance(call, dict) or call.get("type") != "function":
        raise ValueError("unexpected tool type")
    function = call.get("function")
    if not isinstance(function, dict) or function.get("name") != TOOL:
        raise ValueError("tool denied")
    raw = function.get("arguments")
    if not isinstance(raw, str) or len(raw) > 256:
        raise ValueError("invalid arguments")
    try:
        args = json.loads(raw, object_pairs_hook=unique_fields)
    except ValueError:
        raise ValueError("invalid arguments") from None
    if not INPUT_CHECK.is_valid(args) or args != selected:
        raise ValueError("query mismatch")
    return args


async def replay(service, message, selected):
    return await query(**parse_call(service, message, selected))


def agent_example(follow_up=False):
    """Synthetic Be My Agent payload only. Never reuse a real session or send it."""
    body = {"input_type": "chat", "output_type": "chat",
            "input_value": "[합성] 무료 교육 두 개를 비교해 줘"}
    if follow_up:
        body.update(session_id="synthetic-session", input_value="[합성] 그중 주거 교실은?")
    return body
