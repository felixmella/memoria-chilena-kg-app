"""A run of the prototype as a Langfuse trace: one trace per question, one span per model call.

    PYTHONPATH=. .venv/Scripts/python docs/questions/prototype/trace.py <pass> <id>

It checks that the app could mirror its question log to Langfuse without a new dependency: the
trace goes as OpenTelemetry over HTTP (JSON) to Langfuse's endpoint, with the project's keys as
basic auth. (Langfuse's older ingestion endpoint answers 410, gone; the pipeline uses the
`langfuse` package, which is the other way to do this.) The keys are read from .env:
LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, and LANGFUSE_BASE_URL or LANGFUSE_HOST. Nothing is sent
unless this is run.
"""

import json
import secrets
import sys
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ENV = dotenv_values(HERE.parent.parent.parent / ".env")


def attrs(values: dict) -> list[dict]:
    out = []
    for key, value in values.items():
        if value is None:
            continue
        if isinstance(value, bool):
            out.append({"key": key, "value": {"boolValue": value}})
        elif isinstance(value, int):
            out.append({"key": key, "value": {"intValue": str(value)}})
        elif isinstance(value, float):
            out.append({"key": key, "value": {"doubleValue": value}})
        else:
            out.append({"key": key, "value": {"stringValue": value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)}})
    return out


def main() -> None:
    name, rid = sys.argv[1], sys.argv[2]
    run = json.loads((HERE / "runs" / name / f"{rid}.json").read_text(encoding="utf-8"))
    base = (ENV.get("LANGFUSE_BASE_URL") or ENV.get("LANGFUSE_HOST") or "").rstrip("/")
    if not (base and ENV.get("LANGFUSE_PUBLIC_KEY") and ENV.get("LANGFUSE_SECRET_KEY")):
        raise SystemExit("Langfuse is not configured in .env")
    trace, root = secrets.token_hex(16), secrets.token_hex(8)
    end = time.time_ns()
    start = end - int(run["seconds"] * 1e9)
    spans = [{
        "traceId": trace, "spanId": root, "name": "preguntar", "kind": 1,
        "startTimeUnixNano": str(start), "endTimeUnixNano": str(end),
        "attributes": attrs({
            "langfuse.trace.name": "preguntar", "langfuse.trace.input": run["question"], "langfuse.trace.output": run["answer"],
            "langfuse.trace.tags": ["prototipo", run["graph"]],
            "langfuse.observation.input": run["question"], "langfuse.observation.output": run["answer"],
            "langfuse.trace.metadata.graph": run["graph"], "langfuse.trace.metadata.rows_read": run.get("read_rows"),
            "langfuse.trace.metadata.cited": len((run.get("check") or {}).get("cited") or []),
        }),
    }]
    at = start
    for call in run["calls"]:
        until = at + int(call["seconds"] * 1e9)
        spans.append({
            "traceId": trace, "spanId": secrets.token_hex(8), "parentSpanId": root, "name": call["step"], "kind": 3,
            "startTimeUnixNano": str(at), "endTimeUnixNano": str(until),
            "attributes": attrs({
                "langfuse.observation.type": "generation", "langfuse.observation.model.name": call["model"],
                "langfuse.observation.input": call["user"], "langfuse.observation.output": call["raw"],
                "langfuse.observation.usage_details": {"input": call["prompt_tokens"], "output": call["completion_tokens"]},
                "langfuse.observation.cost_details": {"total": call["cost"]},
                "gen_ai.request.model": call["model"], "gen_ai.usage.input_tokens": call["prompt_tokens"],
                "gen_ai.usage.output_tokens": call["completion_tokens"],
            }),
        })
        at = until
    body = {"resourceSpans": [{"resource": {"attributes": attrs({"service.name": "kgapp-preguntar-prototipo"})},
                               "scopeSpans": [{"scope": {"name": "kgapp.ask"}, "spans": spans}]}]}
    res = httpx.post(f"{base}/api/public/otel/v1/traces", json=body,
                     auth=(ENV["LANGFUSE_PUBLIC_KEY"], ENV["LANGFUSE_SECRET_KEY"]), timeout=30)
    print(res.status_code, res.text[:200], "trace", trace)


if __name__ == "__main__":
    main()
