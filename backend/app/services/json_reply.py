"""Parse a model's JSON reply, tolerating code fences and reasoning text around it.

OpenAI-compatible providers differ: some wrap JSON in ```json fences, and reasoning
models (e.g. Qwen3 on Groq) may prepend <think>...</think>. The schema is still
validated by the caller; this only finds the JSON object.
"""

import ast
import json
import re

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)


def parse_json_reply(raw_content: str):
    """Return the parsed JSON; raise json.JSONDecodeError if no JSON object is present.

    Also accepts text after the object (raw_decode) and, for small local models such as
    SmolVLM / Qwen2.5-0.5B on the Colab server, a single-quoted Python dict.
    """
    cleaned = _JSON_FENCE_RE.sub("", _THINK_RE.sub("", raw_content)).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as first_error:
        start = cleaned.find("{")
        if start == -1:
            raise
        candidate = cleaned[start:]
        try:
            return json.JSONDecoder().raw_decode(candidate)[0]
        except json.JSONDecodeError:
            pass
        match = _JSON_OBJECT_RE.search(candidate)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        end = candidate.rfind("}")
        try:
            value = ast.literal_eval(candidate[: end + 1] if end != -1 else candidate)
        except (SyntaxError, ValueError):
            raise first_error from None
        if not isinstance(value, (dict, list)):
            raise first_error
        return value
