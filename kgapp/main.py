"""The app server: the API of the views, the proxy to Neo4j's Browser, and the built frontend.

    uvicorn kgapp.main:app --port 8000          (KG_DEV=1 also offers the pilot graph)

Every route under /api is read-only. The frontend (web/, built to web/dist) is served at /,
with any path that is not a file falling back to its index.html.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from . import browser_proxy, config, db, downloads, examples, sources


@asynccontextmanager
async def lifespan(_app: FastAPI):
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
        "description": cat.get("description"), "bolt_port": graph.bolt_port,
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


@app.get("/neo4j/{name}/browser", include_in_schema=False)
def browser_slash(name: str, request: Request) -> RedirectResponse:
    query = f"?{request.url.query}" if request.url.query else ""
    return RedirectResponse(f"/neo4j/{name}/browser/{query}")


app.include_router(browser_proxy.router)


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
