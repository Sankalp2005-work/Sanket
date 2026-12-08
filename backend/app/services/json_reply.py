"""Parse a model's JSON reply, tolerating code fences and reasoning text around it.

OpenAI-compatible providers differ: some wrap JSON in ```json fences, and reasoning
models (e.g. Qwen3 on Groq) may prepend <think>...</think>. The schema is still
validated by the caller; this only finds the JSON object.
"""

import json
import re

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)


def parse_json_reply(raw_content: str):
    """Return the parsed JSON; raise json.JSONDecodeError if no JSON object is present."""
    cleaned = _JSON_FENCE_RE.sub("", _THINK_RE.sub("", raw_content)).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = _JSON_OBJECT_RE.search(cleaned)
        if not match:
            raise
        return json.loads(match.group(0))
