"""The app server: the API of the views, Neo4j's Browser and its console (kgapp/browser_proxy.py,
kgapp/console.py), and the built frontend.

    uvicorn kgapp.main:app --port 8000          (KG_DEV=1 also offers the pilot graph)

Every route under /api only reads, except the questions (view 3), which keep each answer in
their own log (kgapp/asklog.py): nothing ever writes to a graph. The frontend (web/, built to
web/dist) is served at /, with any path that is not a file falling back to its index.html.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi import Query as Param
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from neo4j.exceptions import Neo4jError, ServiceUnavailable
from pydantic import BaseModel

from . import ask, asklog, browser_proxy, config, console, db, downloads, examples, explorer, llm, sources, texts


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # The explorer reads each graph's names once, and quotes the stored texts in every answer:
    # both are read now, off the server's loop.
    served = list(config.served_graphs().values())
    for graph in served:
        threading.Thread(target=explorer.warm, args=(graph,), daemon=True).start()
    # The texts, and then their words: the dictionary an answer to a question is checked against.
    for root in {graph.text_root for graph in served}:
        threading.Thread(target=lambda r=root: (texts.warm(r), texts.vocabulary(r)), daemon=True).start()
    yield
    await browser_proxy.close()
    db.close_all()


app = FastAPI(title="Grafo de la Historia Chilena", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json")


def _graph(name: str) -> config.Graph:
    graph = config.served_graphs().get(name)
    if graph is None:
        raise HTTPException(404, f"No se sirve el grafo «{name}».")
    return graph


def graph_info(graph: config.Graph) -> dict:
    cat = graph.catalogue
    return {
        "name": graph.name, "label": graph.label, "summary": graph.summary, "dev": graph.dev,
        "minisites": cat.get("minisites"), "counts": graph.counts,
        "extraction_method": (cat.get("extraction_method") or [None])[0],
        "extraction_model": cat.get("extraction", {}).get("model"),
        "judge_model": cat.get("alignment", {}).get("judge"),
        "embeddings_model": cat.get("alignment", {}).get("embeddings"),
        "doc_parts": cat.get("doc_parts"), "exported_at": cat.get("exported_at"),
        "description": cat.get("description"),
    }


@app.get("/api/graphs")
def list_graphs() -> dict:
    return {"default": config.default_graph(),
            "graphs": [graph_info(g) for g in config.served_graphs().values()]}


@app.get("/api/graphs/{name}/status")
def graph_status(name: str) -> dict:
    """Whether the graph's database answers, and holds what the catalogue says it should."""
    graph = _graph(name)
    try:
        rows = db.read(graph, "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n", timeout=5)
        rels = db.read(graph, "MATCH ()-[r]->() RETURN count(r) AS n", timeout=5)[0]["n"]
    except (ServiceUnavailable, Neo4jError, OSError) as exc:
        return {"name": name, "online": False, "error": type(exc).__name__}
    counts = {r["label"]: r["n"] for r in rows} | {"relationships": rels}
    return {"name": name, "online": True, "counts": counts,
            "matches_catalogue": counts == graph.counts}


@app.get("/api/examples")
def list_examples() -> list[dict]:
    return examples.load()


@app.get("/api/sources")
def list_sources() -> dict:
    return sources.list_sources()


@app.get("/api/sources/{stem}")
def get_source(stem: str) -> dict:
    src = sources.get_source(stem)
    if src is None:
        raise HTTPException(404, f"No hay un minisitio «{stem}» en el corpus.")
    return src


@app.get("/api/downloads")
def list_downloads() -> list[dict]:
    return downloads.listing()


@app.get("/api/downloads/{file}")
def download(file: str) -> Response:
    if file == downloads.TEXTS:
        return Response(downloads.texts_zip(), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{file}"'})
    graph = downloads.graph_files().get(file)
    if graph is None:
        raise HTTPException(404, f"No hay un archivo «{file}».")
    return FileResponse(graph.snapshot, media_type="application/gzip", filename=file)


# --- the explorer (view 2): kgapp/explorer.py ------------------------------------------------

def _answer(read):
    """Run a read of a graph; what goes wrong becomes an answer the page can show."""
    try:
        return read()
    except explorer.BadQuery as exc:
        raise HTTPException(400, str(exc)) from exc
    except (ServiceUnavailable, OSError) as exc:
        raise HTTPException(503, "La base de datos de este grafo no responde.") from exc
    except Neo4jError as exc:
        raise HTTPException(502, "La consulta no se pudo completar.") from exc


@app.get("/api/graphs/{name}/explore")
def explore(name: str, e: list[str] = Param(default=[]), modo: str | None = None,
            desde: int | None = None, hasta: int | None = None, sinfecha: str | None = None,
            amplios: str | None = None, p: list[str] = Param(default=[]), tipo: list[str] = Param(default=[]),
            fuente: list[str] = Param(default=[]), parte: str | None = None, participantes: int | None = None,
            texto: str = "", fila: int = 0, filas: int = explorer.PAGE) -> dict:
    """What a set of filters selects: the parameters are those of the page's own URL; `fila`
    continues a result from that statement on."""
    graph = _graph(name)

    def read():
        query = explorer.parse(e=e, modo=modo, desde=desde, hasta=hasta, sinfecha=sinfecha, amplios=amplios,
                               p=p, tipo=tipo, fuente=fuente, parte=parte, participantes=participantes, texto=texto)
        return explorer.explore(graph, query, skip=max(0, fila), limit=filas)
    return _answer(read)


@app.get("/api/graphs/{name}/entities")
def search_entities(name: str, q: str = "", limit: int = 10) -> list[dict]:
    graph = _graph(name)
    return _answer(lambda: explorer.search(graph, q[:200], limit))


@app.get("/api/graphs/{name}/entities/{key}")
def get_entity(name: str, key: str) -> dict:
    graph = _graph(name)
    found = _answer(lambda: explorer.entity(graph, key)) if explorer.ENTITY_KEY.fullmatch(key) else None
    if found is None:
        raise HTTPException(404, "Esa entidad no está en este grafo.")
    return found


@app.get("/api/graphs/{name}/statements/{sid}")
def get_statement(name: str, sid: str) -> dict:
    graph = _graph(name)
    found = _answer(lambda: explorer.statement(graph, sid)) if explorer.STATEMENT_ID.fullmatch(sid) else None
    if found is None:
        raise HTTPException(404, "Esa afirmación no está en este grafo.")
    return found


# --- the questions (view 3): kgapp/ask.py ------------------------------------------------------

_ask: dict = {}
_ask_lock = threading.Lock()


def ask_client() -> llm.Client | None:
    """The model client the environment describes (None without a key), made once."""
    with _ask_lock:
        if "client" not in _ask:
            _ask["client"] = llm.from_env()
        return _ask["client"]


def ask_limits() -> asklog.Limits:
    with _ask_lock:
        if "limits" not in _ask:
            _ask["limits"] = asklog.Limits(**llm.settings().get("limits", {}))
        return _ask["limits"]


# When the provider refuses the key (not active, or out of balance: ask.PAUSED), the questions
# pause: for PAUSE seconds the page says so and nothing is asked of the provider; then the next
# question tries again, so a balance renewed on the same key takes over by itself (a new key
# goes into .env, and the app started again takes it at once).
PAUSE = 600.0


def paused() -> bool:
    since = _ask.get("paused")
    return since is not None and time.monotonic() - since < PAUSE


class Asked(BaseModel):
    question: str
    again: bool = False          # ask the model even if an answer to this question is kept


@app.get("/api/ask")
def ask_status() -> dict:
    """Whether questions can be asked here (there is a key, and the provider has not refused it
    lately: then `pause` is the notice to show), and how long one may be."""
    stopped = paused()
    return {"available": ask_client() is not None and not stopped, "pause": ask.PAUSED if stopped else None,
            "question_chars": llm.settings().get("limits", {}).get("question_chars", 300), "models": ask.models()}


@app.get("/api/graphs/{name}/ask/examples")
def ask_examples(name: str) -> list[dict]:
    """The questions whose answers are kept in the repository: shown without any model call."""
    graph = _graph(name)
    return [{"id": a["id"], "question": a["question"], "inGraph": a["inGraph"]} for a in asklog.examples(graph.name)]


@app.get("/api/answers/{answer_id}")
def get_answer(answer_id: str) -> dict:
    found = asklog.get(answer_id) if len(answer_id) <= 40 else None
    if found is None:
        raise HTTPException(404, "Esa respuesta no está guardada.")
    return found


@app.post("/api/graphs/{name}/ask")
def ask_question(name: str, body: Asked, request: Request) -> StreamingResponse:
    """A question, answered: one JSON object per line, the steps as they finish and last the
    answer. The same question on the same graph gets the answer already kept, unless `again`."""
    graph = _graph(name)
    limit = llm.settings().get("limits", {}).get("question_chars", 300)
    question = " ".join(body.question.split())
    key = ask.normal(question)
    if not key:
        raise HTTPException(400, "Escriba una pregunta.")
    if len(question) > limit:
        raise HTTPException(400, f"Una pregunta admite hasta {limit} caracteres.")
    using = ask.models()
    setup = ask.setup(using)

    def line(event: dict) -> str:
        return json.dumps(event, ensure_ascii=False) + "\n"

    kept = None if body.again else asklog.find(graph.name, key, setup)
    if kept is not None:
        return StreamingResponse(iter([line({"step": "respuesta", "answer": {**kept, "kept": True}})]), media_type="application/x-ndjson")
    client = ask_client()
    if client is None:
        raise HTTPException(503, "Esta instalación no tiene un modelo de lenguaje configurado: solo muestra las respuestas guardadas.")
    if paused():
        return StreamingResponse(iter([line({"step": "pausa", "message": ask.PAUSED})]), media_type="application/x-ndjson")
    limits = ask_limits()
    refusal = limits.take(request.client.host if request.client else "?")
    if refusal:
        raise HTTPException(429, refusal)
    if not limits.slots.acquire(blocking=False):
        raise HTTPException(429, "Hay muchas preguntas en este momento. Intente de nuevo en un minuto.")

    def stream():
        try:
            for event in ask.answer(graph, question, client, using):
                if event["step"] == "respuesta":
                    try:
                        asklog.save(event["answer"], event["trace"], key, setup)
                    except Exception as exc:  # noqa: BLE001 (an answer is not lost for its log)
                        print(f"ask: the answer {event['answer']['id']} was not logged: {exc}", file=sys.stderr)
                    if event["answer"]["kind"] == "pausa":
                        # Kept in the log, as the day the service stopped; shown as a notice, not an answer.
                        _ask["paused"] = time.monotonic()
                        print(f"ask: the provider refused the key ({event['trace'].get('failed')}): questions paused "
                              f"for {PAUSE / 60:.0f} min; renew the key or its balance (.env, DEEPINFRA_API_KEY)", file=sys.stderr)
                        yield line({"step": "pausa", "message": event["answer"]["text"]})
                    else:
                        yield line({"step": "respuesta", "answer": event["answer"]})
                else:
                    yield line(event)
        except (ServiceUnavailable, Neo4jError, OSError):
            yield line({"step": "error", "message": "La base de datos de este grafo no responde."})
        except Exception as exc:  # noqa: BLE001 (the page is told; the cause goes to the server's log)
            print(f"ask: {type(exc).__name__}: {exc}", file=sys.stderr)
            yield line({"step": "error", "message": "La pregunta no se pudo responder."})
        finally:
            limits.slots.release()
    return StreamingResponse(stream(), media_type="application/x-ndjson")


@app.get("/neo4j/{name}/browser", include_in_schema=False)
def browser_slash(name: str, request: Request) -> RedirectResponse:
    query = f"?{request.url.query}" if request.url.query else ""
    return RedirectResponse(f"/neo4j/{name}/browser/{query}")


app.include_router(browser_proxy.router)
app.include_router(console.router)


# --- the built frontend --------------------------------------------------------------------

if config.WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=config.WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path.startswith(("api/", "neo4j/")):
            raise HTTPException(404)
        file = (config.WEB_DIST / path).resolve()
        if path and file.is_file() and config.WEB_DIST.resolve() in file.parents:
            return FileResponse(file)
        return FileResponse(Path(config.WEB_DIST / "index.html"))
