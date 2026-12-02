"""Neo4j's own Browser, served from under this app's origin so the Cypher view can frame it.

Neo4j serves its Browser with `X-Frame-Options: DENY` and `frame-ancestors 'none'`, which
forbid any page from framing it. This proxy serves the same files at
`/neo4j/<graph>/browser/` with framing allowed for this origin only, and the rest of Neo4j's
headers kept. Being same-origin also lets the Cypher view put an example query into the
Browser's editor.

The Browser looks for its connection at its own path minus `/browser` (here
`/neo4j/<graph>/`), and Neo4j's answer there is rewritten to name the console's address in
this app. The Browser connects there over HTTP (Neo4j's Query API), and its queries go through
kgapp/console.py, under that module's rules; nothing else of Neo4j's HTTP is reachable from
here, and visitors are not offered Bolt (2026-12-02).

Two of the Browser's files are served adapted, so that it shows the editor and its results
with the database overview and the history beside them, and nothing else (2026-12-01, the
author's request): its entry script with two of its own switches for where it runs turned
off, and its page with a style that hides what the console does not need (`adapted`).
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


# The Browser is built with switches for where it runs (Aura, Desktop, bundled with Neo4j).
# Off here: the welcome frame it opens with (Neo4j's cards and guides) and the links to Neo4j's
# cloud service. Its connection bar has a switch too, but the bar is what reconnects the Browser
# by itself, so it is hidden instead.
SWITCHED_OFF = ("query:welcome-frame", "query:community-punch-out")
# Hidden: the connection bar (the instance, database and user menus: the connection is the
# app's), and the side panel's items other than the database overview and the history (saved
# queries, the Cypher reference, parameters and settings: the console is read-only).
HIDDEN = ('main > div:has(> [data-testid="instance-menu-button"])',
          *(f'li:has(> button[aria-label="{item}"])'
            for item in ("Saved Cypher", "Cypher reference", "Parameters", "Settings")))
STYLE = "<style>" + ", ".join(HIDDEN) + " { display: none !important; }</style>"
ENTRY = re.compile(r"assets/index-[\w-]+\.js")


def adapted(path: str, body: bytes) -> bytes:
    """A file of the Browser as the Cypher view shows it: its page with the style above, its
    entry script with the switches above off, anything else as it is. Matched exactly on the
    Browser bundled with neo4j:5.26.30 (docker-compose.yml pins it): a Browser without them
    is served unchanged, and shows all of itself."""
    if path in ("", "index.html"):
        return body.replace(b"</head>", STYLE.encode() + b"</head>", 1)
    if ENTRY.fullmatch(path):
        for switch in SWITCHED_OFF:
            body = body.replace(f'"{switch}":!0'.encode(), f'"{switch}":!1'.encode())
    return body


def _adapts(path: str) -> bool:
    return path in ("", "index.html") or ENTRY.fullmatch(path) is not None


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
    # The console's address is this app's (kgapp/console.py). The Browser fills its connection
    # form from `bolt_direct`, whatever its scheme: it is named there for a visitor whose
    # Browser was not handed its connection (web/src/pages/Cypher.tsx).
    here = f"{request.url.scheme}://{request.url.netloc}/neo4j/{name}"
    return JSONResponse({"bolt_direct": here, "query": here + "/db/{databaseName}/query/v2",
                         "neo4j_version": doc.get("neo4j_version"),
                         "neo4j_edition": doc.get("neo4j_edition")})


@router.api_route("/neo4j/{name}/browser/{path:path}", methods=["GET", "HEAD"])
async def browser_files(name: str, path: str, request: Request) -> Response:
    graph = _graph(name)
    url = f"{graph.http_base()}/browser/{path}"
    forward = {k: v for k, v in request.headers.items()
               if k.lower() in ("accept", "accept-encoding", "if-none-match", "if-modified-since",
                                "range", "user-agent")}
    if request.method == "GET" and _adapts(path):
        # Read whole (decoded, and never a part or a "not modified"), adapted, and sent as one.
        keep = {k: v for k, v in forward.items() if k.lower() in ("accept", "user-agent")}
        try:
            upstream = await client().get(url, headers=keep, params=request.query_params)
        except httpx.HTTPError:
            raise HTTPException(502, f"La base de datos de «{name}» no responde.")
        body = adapted(path, upstream.content) if upstream.status_code == 200 else upstream.content
        headers = {k: v for k, v in response_headers(upstream.headers).items() if k.lower() != "content-encoding"}
        return Response(body, status_code=upstream.status_code, headers=headers)
    try:
        req = client().build_request(request.method, url, headers=forward,
                                     params=request.query_params)
        upstream = await client().send(req, stream=True)
    except httpx.HTTPError:
        raise HTTPException(502, f"La base de datos de «{name}» no responde.")
    return StreamingResponse(upstream.aiter_raw(), status_code=upstream.status_code,
                             headers=response_headers(upstream.headers),
                             background=BackgroundTask(upstream.aclose))
