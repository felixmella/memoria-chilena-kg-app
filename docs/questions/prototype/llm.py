"""The model client of the prototype: DeepInfra's chat completions over httpx, with a ledger.

Every call is appended to ledger.jsonl with its tokens and the cost DeepInfra reports, and the
client refuses to call once the ledger passes BUDGET_USD: the design session had less than a
dollar to spend. Parameters follow the pipeline's models.json: no reasoning, temperature 0.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
LEDGER = HERE / "ledger.jsonl"
BASE_URL = "https://api.deepinfra.com/v1/openai"
MODEL = "deepseek-ai/DeepSeek-V4.1-Flash-1017"     # reads the question and plans the queries
WRITER = "zai-org/GLM-5.3-Flash"                  # writes the answer (docs/QUESTIONS.md, "Which model")
BUDGET_USD = 0.45

_env = dotenv_values(ROOT / ".env")
_http = httpx.Client(timeout=120)


def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    return sum(json.loads(line).get("cost") or 0.0 for line in LEDGER.read_text(encoding="utf-8").splitlines() if line)


def chat(messages: list[dict], *, schema: dict | None = None, json_object: bool = False, model: str = MODEL,
         max_tokens: int = 1500, tag: str = "", extra: dict | None = None) -> dict:
    """One call. Returns {"content", "usage", "cost", "seconds", "finish"}."""
    if spent() >= BUDGET_USD:
        raise RuntimeError(f"Budget of USD {BUDGET_USD} reached ({spent():.4f}): no more calls.")
    body = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0,
            "reasoning_effort": "none", **(extra or {})}
    if schema is not None:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema, "strict": True}}
    elif json_object:
        body["response_format"] = {"type": "json_object"}
    t0 = time.monotonic()
    res = _http.post(f"{BASE_URL}/chat/completions", json=body,
                     headers={"Authorization": f"Bearer {_env['DEEPINFRA_API_KEY']}"})
    seconds = time.monotonic() - t0
    if res.status_code != 200:
        raise RuntimeError(f"{res.status_code}: {res.text[:500]}")
    data = res.json()
    usage = data.get("usage") or {}
    choice = data["choices"][0]
    out = {"content": choice["message"].get("content") or "", "usage": usage, "cost": usage.get("estimated_cost"),
           "seconds": round(seconds, 2), "finish": choice.get("finish_reason"),
           "reasoning": choice["message"].get("reasoning_content")}
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "tag": tag, "model": model,
                            "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
                            "cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
                            "cost": usage.get("estimated_cost"), "seconds": out["seconds"]}) + "\n")
    return out
