"""The model client of the questions (view 3): one call that must answer in JSON.

Every model is open-weight and served by DeepInfra (DEEPINFRA_API_KEY) through the chat
completions protocol, or by another server that speaks it when LLM_BASE_URL points there (a
local one, say). The request is made with httpx: no vendor package, and nothing is ever sent
anywhere but the configured endpoint.

Which model does which step, and the parameters each model gets, are in config/app.json
("ask"), as the pipeline keeps them in its models.json: a reasoning model thinks for seconds
unless told `reasoning_effort: none`, and a server may refuse a parameter a model does not
have. A name may carry a variant after "@" (`org/name@thinking`): the same model, called with
that entry's parameters.

Tests and development use `Fake`, which answers from a function: no test makes a paid call.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from typing import Callable, Protocol

import httpx

from . import config

DEEPINFRA = "https://api.deepinfra.com/v1/openai"


class ModelError(RuntimeError):
    """A step that got no usable answer. `kind` says whose fault it is: "refused" (the key or
    its balance: 401, 402, 403), "busy" (the endpoint: timeouts, 429, 5xx), "request" (the
    call itself: 400, 422), "invalid" (twice an answer that is not the JSON asked for)."""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind, self.detail = kind, detail


@dataclass
class Call:
    """One call as the log keeps it: what was sent, what came back, and what it cost."""
    step: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    cost: float = 0.0
    seconds: float = 0.0
    finish: str = ""
    sent: str = ""
    got: str = ""

    def public(self) -> dict:
        """What the page shows of a call: not its text."""
        return {k: v for k, v in asdict(self).items() if k not in ("sent", "got")}


class Client(Protocol):
    def ask(self, step: str, model: str, system: str, user: str, schema: dict, max_tokens: int) -> tuple[dict, list[Call]]:
        """The model's answer as an object, and the calls it took (two when the first answer
        was cut or was not JSON). Raises ModelError."""


def load_env() -> None:
    """The keys of a local .env (gitignored), for the development server and the commands."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # the keys then come from the environment alone
        return
    load_dotenv(config.ROOT / ".env")


def settings() -> dict:
    return config.app_config().get("ask", {})


def params(model: str) -> dict:
    """The request parameters of a model: the defaults, then its own entry."""
    conf = settings().get("params", {})
    return {**conf.get("defaults", {}), **conf.get("models", {}).get(model, {})}


def parse(text: str) -> dict | None:
    """The object in a model's answer: JSON, alone or inside a fence of code."""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    try:
        found = json.loads(text)
    except json.JSONDecodeError:
        return None
    return found if isinstance(found, dict) else None


class Http:
    """The endpoint, over HTTP."""

    def __init__(self, base_url: str, key: str, timeout: float = 60.0, transport: httpx.BaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.http = httpx.Client(timeout=timeout, transport=transport, headers={"Authorization": f"Bearer {key}"})

    def _once(self, step: str, model: str, system: str, user: str, schema: dict, max_tokens: int) -> tuple[dict | None, Call]:
        own = {"max_tokens": max_tokens, **params(model)}
        how = own.pop("json", "schema")
        body = {"model": model.split("@", 1)[0], "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], **own}
        body["response_format"] = ({"type": "json_schema", "json_schema": {"name": step, "schema": schema, "strict": True}}
                                   if how == "schema" else {"type": "json_object"})
        start = time.monotonic()
        try:
            res = self.http.post(f"{self.base_url}/chat/completions", json=body)
        except httpx.HTTPError as exc:
            raise ModelError("busy", type(exc).__name__) from exc
        seconds = round(time.monotonic() - start, 2)
        if res.status_code in (401, 402, 403):
            raise ModelError("refused", str(res.status_code))
        if res.status_code == 429 or res.status_code >= 500:
            raise ModelError("busy", str(res.status_code))
        if res.status_code != 200:
            raise ModelError("request", f"{res.status_code} {res.text[:300]}")
        data = res.json()
        usage = data.get("usage") or {}
        choice = (data.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        call = Call(step=step, model=model, prompt_tokens=usage.get("prompt_tokens") or 0,
                    completion_tokens=usage.get("completion_tokens") or 0,
                    cached_tokens=(usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0,
                    reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0,
                    cost=usage.get("estimated_cost") or 0.0, seconds=seconds, finish=choice.get("finish_reason") or "",
                    sent=user, got=text)
        return parse(text), call

    def ask(self, step: str, model: str, system: str, user: str, schema: dict, max_tokens: int) -> tuple[dict, list[Call]]:
        calls = []
        for _ in (1, 2):                 # an answer that is cut or is not JSON is asked for once more
            found, call = self._once(step, model, system, user, schema, max_tokens)
            calls.append(call)
            if found is not None:
                return found, calls
        raise ModelError("invalid", f"{step}: {calls[-1].finish}")


class Fake:
    """A client that answers from a function of the step and what it was sent: for tests, and
    for trying the page without a key. The function returns the object, or raises ModelError."""

    def __init__(self, answer: Callable[[str, str, str], dict]):
        self.answer = answer
        self.calls: list[Call] = []

    def ask(self, step: str, model: str, system: str, user: str, schema: dict, max_tokens: int) -> tuple[dict, list[Call]]:
        found = self.answer(step, system, user)
        call = Call(step=step, model=model, sent=user, got=json.dumps(found, ensure_ascii=False), finish="stop")
        self.calls.append(call)
        return found, [call]


def from_env() -> Http | None:
    """The client the environment describes, or None when there is no key: the questions then
    show only the answers already kept."""
    load_env()
    base = os.environ.get("LLM_BASE_URL")
    if base:
        return Http(base, os.environ.get("LLM_API_KEY") or "local")
    key = os.environ.get("DEEPINFRA_API_KEY")
    return Http(DEEPINFRA, key) if key else None
