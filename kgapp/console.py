"""The Cypher view's queries: Neo4j's Query API, reached only through this app, under its rules.

Neo4j's Browser (kgapp/browser_proxy.py serves it) connects over HTTP to `/neo4j/<graph>`,
and sends each query to `/neo4j/<graph>/db/<database>/query/v2` (`.../tx/...` for its
explicit transactions). This module forwards them to the graph's Neo4j, whose own ports stay
reachable only from the machine that runs it (docker-compose.yml): the console needs no port,
certificate or firewall opening of its own, and under HTTPS it is HTTPS like the rest of the
app. Bolt is not offered to visitors.

Anyone can send these requests from any program, so the rules hold here, not in the Browser.
They answer what was measured on 2026-12-02 against a database reached directly (docs/PLAN.md,
"For a public deployment"):
- read access, whatever a request asks, and no impersonation;
- a transaction's time is the databases' own 10 s (db.transaction.timeout), and only that: a
  client may otherwise ask for longer, or for no limit, over Bolt (which is why visitors do not
  get Bolt) and over the Query API, whose `maxExecutionTime` Neo4j 5.26 applies, in seconds,
  when a transaction begins (it ignores it on a single query; the Browser sends milliseconds).
  The field is dropped;
- nothing that sees or stops other people's work (SHOW and TERMINATE TRANSACTIONS, the dbms.kill
  and dbms.list procedures): the app's own queries run on the same databases;
- on the system database, only the reads the Browser makes of it: that database accepts writes
  (its users) even when the graph's is read-only; and no statement reaches it through `USE`;
- each visitor's requests run PER_VISITOR at a time and each graph's PER_GRAPH at a time; the
  others wait their turn, so the console never takes the whole database from the explorer and
  the questions.

What cannot be stopped from here, a loop inside a single expression, which ignores both the
time limit and termination, is stopped by the databases' health check (docker-compose.yml).
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable
from typing import Any

import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

from . import browser_proxy, config

router = APIRouter()

QUERY_TIME = 10               # seconds: the databases' db.transaction.timeout (docker-compose.yml);
                               # the slowest example takes under 1 s
PER_VISITOR, PER_GRAPH = 2, 4  # requests running at once
WAIT = 30.0                    # seconds a request waits for its turn
MAX_REQUEST = 256 * 1024       # bytes of a request's body
MAX_ANSWER = 64 * 1024 * 1024  # bytes of an answer passed on (the Browser shows 1,000 rows)
DEADLINE = QUERY_TIME + 20     # seconds a request may take from its turn to its last byte

DATABASES = ("neo4j", "system")
# A request's fields that are passed on; not maxExecutionTime (a time of its own) nor
# impersonatedUser, and accessMode is always READ.
KEPT = ("statement", "parameters", "includeCounters", "bookmarks")
TX_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

# Seeing or stopping other people's work, on any database.
OTHERS = re.compile(r"\bTERMINATE\b|\bSHOW\s+TRANSACTIONS?\b|\bdbms\s*\.\s*(?:kill|list)\w*", re.I)
# A statement sent to the graph's database that names the system database.
TO_SYSTEM = re.compile(r"\bUSE\s+system\b", re.I)
# The reads of the system database the Browser makes (its version, its databases, the user it
# is connected as, the functions and procedures for its editor).
SYSTEM_READS = re.compile(
    r"(?:SHOW\b|CALL\s+(?:db\s*\.\s*ping|dbms\s*\.\s*(?:components|info|clientConfig|"
    r"licenseAgreementDetails|showCurrentUser))\s*\()", re.I)


def code(statement: str) -> str:
    """A statement's code, for the checks: string literals emptied, comments removed and
    backquoted names unquoted, so that neither a string nor a comment can hide a word or
    make one up."""
    out: list[str] = []
    i, n = 0, len(statement)
    while i < n:
        c = statement[i]
        if c in "'\"":
            j = i + 1
            while j < n and statement[j] != c:
                j += 2 if statement[j] == "\\" else 1
            out.append(c + c)
            i = j + 1
        elif statement.startswith("//", i):
            j = statement.find("\n", i)
            i = n if j < 0 else j
        elif statement.startswith("/*", i):
            j = statement.find("*/", i + 2)
            out.append(" ")
            i = n if j < 0 else j + 2
        elif c == "`":
            j = statement.find("`", i + 1)
            out.append(statement[i + 1:] if j < 0 else statement[i + 1:j])
            i = n if j < 0 else j + 1
        else:
            out.append(c)
            i += 1
    return " ".join("".join(out).split())


def refusal(database: str, statement: str) -> str | None:
    """Why a statement may not run on this database from the console, in Spanish; None if it may."""
    text = code(statement)
    if OTHERS.search(text):
        return "La consola no muestra ni detiene las consultas de otros."
    if database == "system" and text and not SYSTEM_READS.match(text):
        return "En la base de datos del sistema la consola solo lee su descripción."
    if database != "system" and TO_SYSTEM.search(text):
        return "La consola no consulta la base de datos del sistema."
    return None


def rewritten(database: str, body: Any) -> dict | str:
    """A request's body as it is passed on (read access, no time of its own, only known
    fields), or why it is refused."""
    if not isinstance(body, dict):
        return "La consulta no tiene el formato del Query API."
    statement = body.get("statement")
    if statement is not None:
        if not isinstance(statement, str):
            return "La consulta no tiene el formato del Query API."
        why = refusal(database, statement)
        if why:
            return why
    out = {k: body[k] for k in KEPT if k in body}
    out["accessMode"] = "READ"
    return out


def error(status: int, message: str, code_: str = "Neo.ClientError.Request.Invalid") -> JSONResponse:
    """An answer in the Query API's form, which the Browser shows as Neo4j's own errors."""
    return JSONResponse({"errors": [{"code": code_, "message": message}]}, status_code=status)


class Turns:
    """Requests running at once: so many per visitor and so many per graph; the others wait."""

    def __init__(self, per_visitor: int = PER_VISITOR, per_graph: int = PER_GRAPH):
        self.per_visitor, self.per_graph = per_visitor, per_graph
        self.visitors: dict[str, list] = {}      # visitor -> [semaphore, requests holding or waiting]
        self.graphs: dict[str, asyncio.Semaphore] = {}

    async def take(self, visitor: str, graph: str, wait: float = WAIT) -> Callable[[], None] | None:
        """Wait for a turn; give back how to end it, or None when the wait was too long."""
        entry = self.visitors.setdefault(visitor, [asyncio.Semaphore(self.per_visitor), 0])
        entry[1] += 1
        mine = entry[0]
        shared = self.graphs.setdefault(graph, asyncio.Semaphore(self.per_graph))
        got: list[asyncio.Semaphore] = []

        def end() -> None:
            for sem in got:
                sem.release()
            got.clear()
            entry[1] -= 1
            if entry[1] == 0 and self.visitors.get(visitor) is entry:
                del self.visitors[visitor]

        try:
            async with asyncio.timeout(wait):
                await mine.acquire()
                got.append(mine)
                await shared.acquire()
                got.append(shared)
        except TimeoutError:
            end()
            return None
        except BaseException:
            end()
            raise
        return end


turns = Turns()


async def forward(request: Request, name: str, database: str, rest: str) -> Response:
    graph = config.served_graphs().get(name)
    if graph is None:
        return error(404, f"No se sirve el grafo «{name}».")
    if database not in DATABASES:
        return error(404, f"La consola no consulta la base de datos «{database}».")
    payload = b""
    if request.method == "POST":
        raw = await request.body()
        if len(raw) > MAX_REQUEST:
            return error(413, "La consulta es demasiado larga para la consola.")
        try:
            body = rewritten(database, json.loads(raw or b"{}"))
        except ValueError:
            body = "La consulta no tiene el formato del Query API."
        if isinstance(body, str):
            return error(403, body, "Neo.ClientError.Security.Forbidden")
        payload = json.dumps(body, ensure_ascii=False).encode()

    turn = await turns.take(request.client.host if request.client else "?", graph.name)
    if turn is None:
        return error(503, "Hay muchas consultas en curso. Intente de nuevo en un momento.",
                     "Neo.TransientError.Request.ResourceExhaustion")
    loop = asyncio.get_running_loop()
    upstream: httpx.Response | None = None
    ended = False

    def end() -> None:
        nonlocal ended
        if not ended:
            ended = True
            turn()

    def late() -> None:
        # A turn ends even if its answer was never passed on (the visitor left before it began).
        if not ended:
            end()
            if upstream is not None:
                loop.create_task(upstream.aclose())
    loop.call_later(2 * DEADLINE + 5, late)

    headers = {k: v for k, v in request.headers.items()
               if k.lower() in ("accept", "content-type", "neo4j-cluster-affinity")}
    url = f"{graph.http_base()}/db/{database}/query/v2{rest}"
    try:
        upstream = await browser_proxy.client().send(
            browser_proxy.client().build_request(
                request.method, url, content=payload or None, headers=headers,
                timeout=httpx.Timeout(DEADLINE, connect=5.0)),
            stream=True)
    except httpx.HTTPError:
        end()
        return error(502, f"La base de datos de «{name}» no responde.",
                     "Neo.TransientError.General.DatabaseUnavailable")
    answer = upstream

    async def passed_on():
        sent = 0
        try:
            async with asyncio.timeout(DEADLINE):
                async for chunk in answer.aiter_bytes():
                    sent += len(chunk)
                    if sent > MAX_ANSWER:
                        break
                    yield chunk
        except (TimeoutError, httpx.HTTPError):
            pass
        finally:
            await answer.aclose()
            end()

    kept = {k: v for k, v in answer.headers.items()
            if k.lower() in ("content-type", "neo4j-cluster-affinity")}
    return StreamingResponse(passed_on(), status_code=answer.status_code, headers=kept)


@router.post("/neo4j/{name}/db/{database}/query/v2")
async def query(name: str, database: str, request: Request) -> Response:
    return await forward(request, name, database, "")


@router.post("/neo4j/{name}/db/{database}/query/v2/tx")
async def begin(name: str, database: str, request: Request) -> Response:
    return await forward(request, name, database, "/tx")


@router.api_route("/neo4j/{name}/db/{database}/query/v2/tx/{tx}", methods=["POST", "DELETE"])
async def within(name: str, database: str, tx: str, request: Request) -> Response:
    if not TX_ID.fullmatch(tx):
        return error(404, "No hay una transacción con ese nombre.")
    return await forward(request, name, database, f"/tx/{tx}")


@router.post("/neo4j/{name}/db/{database}/query/v2/tx/{tx}/commit")
async def commit(name: str, database: str, tx: str, request: Request) -> Response:
    if not TX_ID.fullmatch(tx):
        return error(404, "No hay una transacción con ese nombre.")
    return await forward(request, name, database, f"/tx/{tx}/commit")
