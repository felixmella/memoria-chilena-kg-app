"""Neo4j's own Browser, served from under this app's origin so the Cypher view can frame it.

Neo4j serves its Browser with `X-Frame-Options: DENY` and `frame-ancestors 'none'`, which
forbid any page from framing it. This proxy serves the same files at
`/neo4j/<graph>/browser/` with framing allowed for this origin only, and the rest of Neo4j's
headers kept. Being same-origin also lets the Cypher view put an example query into the
Browser's editor.

The Browser looks for its connection at its own path minus `/browser` (here
`/neo4j/<graph>/`), and Neo4j's answer there is rewritten to name the graph's Bolt port on
the host the user's page came from. Only those two paths are proxied: Neo4j's HTTP query
endpoints stay unreachable from here, and the Browser talks to the database over Bolt.
"""

from __future__ import annotations

import re

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.background import BackgroundTask

from . import config

router = APIRouter()

# Hop-by-hop headers, and those the proxy recomputes.
DROP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade",
        "proxy-authenticate", "proxy-authorization", "content-length", "x-frame-options"}

_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=5.0))
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def frameable_csp(csp: str) -> str:
    """Neo4j's Content-Security-Policy with frame-ancestors relaxed to this origin."""
    if re.search(r"frame-ancestors[^;]*", csp):
        return re.sub(r"frame-ancestors[^;]*", "frame-ancestors 'self'", csp)
    return csp.rstrip("; ") + "; frame-ancestors 'self'"


def response_headers(upstream: httpx.Headers) -> dict[str, str]:
    headers = {k: v for k, v in upstream.items() if k.lower() not in DROP}
    for k in list(headers):
        if k.lower() == "content-security-policy":
            headers[k] = frameable_csp(headers[k])
    return headers


def _graph(name: str) -> config.Graph:
    graph = config.served_graphs().get(name)
    if graph is None:
        raise HTTPException(404, f"No se sirve el grafo «{name}».")
    return graph


@router.get("/neo4j/{name}")
@router.get("/neo4j/{name}/")
async def discovery(name: str, request: Request) -> Response:
    graph = _graph(name)
    try:
        upstream = await client().get(graph.http_base() + "/", headers={"Accept": "application/json"})
    except httpx.HTTPError:
        raise HTTPException(502, f"La base de datos de «{name}» no responde.")
    doc = upstream.json()
    bolt = f"bolt://{request.url.hostname}:{graph.bolt_port}"
    return JSONResponse({"bolt_routing": bolt, "bolt_direct": bolt,
                         "neo4j_version": doc.get("neo4j_version"),
                         "neo4j_edition": doc.get("neo4j_edition")})


@router.api_route("/neo4j/{name}/browser/{path:path}", methods=["GET", "HEAD"])
async def browser_files(name: str, path: str, request: Request) -> Response:
    graph = _graph(name)
    url = f"{graph.http_base()}/browser/{path}"
    forward = {k: v for k, v in request.headers.items()
               if k.lower() in ("accept", "accept-encoding", "if-none-match", "if-modified-since",
                                "range", "user-agent")}
    try:
        req = client().build_request(request.method, url, headers=forward,
                                     params=request.query_params)
        upstream = await client().send(req, stream=True)
    except httpx.HTTPError:
        raise HTTPException(502, f"La base de datos de «{name}» no responde.")
    return StreamingResponse(upstream.aiter_raw(), status_code=upstream.status_code,
                             headers=response_headers(upstream.headers),
                             background=BackgroundTask(upstream.aclose))
