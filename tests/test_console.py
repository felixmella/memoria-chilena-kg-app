"""The Cypher view's console (kgapp/console.py): the rules a request meets, offline; and, through
the running app at :8080 (KG_APP_URL), what a visitor's own program meets when it sends Neo4j's
Query API requests to it, as anyone can. On 2026-12-02 these got through to a database reached
directly: a client's own (longer, or no) time limit, writes to the system database's users,
seeing and stopping other people's queries (the app's included)."""

import asyncio
import os
import re
import threading
import time
from pathlib import Path

import httpx
import pytest

from kgapp import console

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get("KG_APP_URL", "http://127.0.0.1:8080").rstrip("/")


# --- the rules, offline ----------------------------------------------------------------------

def test_strings_and_comments_neither_hide_nor_make_up_a_word():
    assert console.code("RETURN 'TERMINATE' AS t // TERMINATE") == "RETURN '' AS t"
    assert console.code("SHOW/* x */TRANSACTIONS") == "SHOW TRANSACTIONS"
    assert console.code("CALL `dbms`.`killConnections`([])") == "CALL dbms.killConnections([])"
    # A string that looks like the start of a comment does not hide what follows it.
    hidden = "SHOW TRANSACTIONS YIELD transactionId AS id WHERE id <> '/*' TERMINATE TRANSACTIONS id // */"
    assert "TERMINATE" in console.code(hidden)
    assert console.code(r"RETURN 'it\'s' AS s") == "RETURN '' AS s"


@pytest.mark.parametrize("database, statement", [
    ("neo4j", "SHOW TRANSACTIONS"),
    ("neo4j", "show transactions yield transactionId terminate transactions transactionId yield message return message"),
    ("neo4j", "TERMINATE TRANSACTION 'neo4j-transaction-1'"),
    ("neo4j", "CALL dbms.killConnections(['bolt-1'])"),
    ("neo4j", "CALL `dbms`.`killConnection`('bolt-1')"),
    ("neo4j", "CALL dbms . listConnections()"),
    ("neo4j", "USE system CALL dbms.components()"),
    ("neo4j", "USE `system` SHOW USERS"),
    ("system", "CREATE USER intruso SET PASSWORD 'intruso-1234'"),
    ("system", "ALTER USER neo4j SET PASSWORD 'otra-clave-1234'"),
    ("system", "/* SHOW */ DROP USER neo4j"),
    ("system", "CALL dbms.upgrade()"),
    ("system", "SHOW TRANSACTIONS"),
])
def test_refused(database, statement):
    assert console.refusal(database, statement)


@pytest.mark.parametrize("database, statement", [
    # what the Browser asks of each database (its overview, its editor, its connection)
    ("system", " SHOW FUNCTIONS YIELD *"),
    ("system", "SHOW DATABASES YIELD *;"),
    ("system", "SHOW CURRENT USER"),
    ("system", "CALL db.ping()"),
    ("system", "CALL dbms.components() YIELD versions, edition, name;"),
    ("system", "CALL dbms.clientConfig() YIELD name, value"),
    ("system", "CALL dbms.info();"),
    ("system", "CALL dbms.licenseAgreementDetails();"),
    ("neo4j", "SHOW INDEXES"),
    ("neo4j", "CALL db.schema.visualization() YIELD nodes, relationships"),
    # and a visitor's queries, whatever their strings say
    ("neo4j", "MATCH (e:Entity) WHERE e.canonical_name CONTAINS 'terminate' RETURN e LIMIT 5"),
    ("neo4j", "MATCH (s:Statement) WHERE s.predicate = 'use system' RETURN s // SHOW TRANSACTIONS"),
])
def test_allowed(database, statement):
    assert console.refusal(database, statement) is None


def test_a_request_is_passed_on_read_only_without_a_time_of_its_own_and_with_known_fields_only():
    # Neo4j 5.26 applies maxExecutionTime, in seconds, when a transaction begins: it is dropped,
    # and the databases' own 10 s holds.
    body = console.rewritten("neo4j", {"statement": "RETURN 1", "parameters": {"a": 1}, "includeCounters": True,
                                       "accessMode": "WRITE", "impersonatedUser": "neo4j",
                                       "maxExecutionTime": 3600, "other": 1})
    assert body == {"statement": "RETURN 1", "parameters": {"a": 1}, "includeCounters": True, "accessMode": "READ"}
    assert console.rewritten("neo4j", {"maxExecutionTime": 3600}) == {"accessMode": "READ"}      # a begin
    assert isinstance(console.rewritten("system", {"statement": "CREATE USER x SET PASSWORD 'abcdefgh'"}), str)
    assert isinstance(console.rewritten("neo4j", ["RETURN 1"]), str)
    assert isinstance(console.rewritten("neo4j", {"statement": 1}), str)


def test_a_visitors_requests_wait_their_turn():
    async def scenario():
        turns = console.Turns(per_visitor=2, per_graph=3)
        a1, a2 = await turns.take("a", "g"), await turns.take("a", "g")
        assert await turns.take("a", "g", wait=0.05) is None          # a third waits, and gives up
        b1 = await turns.take("b", "g")                                # another visitor still has a turn
        assert await turns.take("c", "g", wait=0.05) is None          # but the graph's are all taken
        waiting = asyncio.create_task(turns.take("a", "g", wait=1))
        await asyncio.sleep(0.01)
        a1()
        b1()
        a3 = await waiting
        assert a3 is not None
        for end in (a2, a3):
            end()
        assert turns.visitors == {}                                   # nothing kept of visitors gone
    asyncio.run(scenario())


def test_the_databases_listen_only_on_this_machine():
    """Visitors reach a database only through the app: every port of every service is bound to
    127.0.0.1, so the console's rules cannot be gone around."""
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    ports = re.findall(r'ports:\s*\[([^\]]*)\]', compose)
    assert ports and all(p.strip().strip('"').startswith("127.0.0.1:") for line in ports for p in line.split(","))


# --- through the running app -----------------------------------------------------------------

def post(path, body, database="neo4j", graph="corpus-final", timeout=60):
    return httpx.post(f"{BASE}/neo4j/{graph}/db/{database}/query/v2{path}", json=body, timeout=timeout,
                      headers={"Accept": "application/json"})


@pytest.fixture(scope="module")
def app():
    try:
        httpx.get(BASE + "/api/graphs", timeout=3).raise_for_status()
    except httpx.HTTPError as exc:
        pytest.skip(f"the app is not up at {BASE}: {exc}")


def error_of(res):
    return res.json()["errors"][0]


@pytest.mark.integration
def test_the_console_reads(app):
    res = post("", {"statement": "MATCH (s:Statement) RETURN count(s) AS n"})
    assert res.status_code == 202 and res.json()["data"]["values"][0][0] > 50_000
    assert post("", {"statement": "SHOW DATABASES YIELD name"}, database="system").status_code == 202


@pytest.mark.integration
@pytest.mark.parametrize("body", [
    {"statement": "CREATE (n:Intruso) RETURN n"},
    {"statement": "CREATE (n:Intruso) RETURN n", "accessMode": "WRITE", "impersonatedUser": "neo4j"},
])
def test_the_console_cannot_write(app, body):
    for path in ("", "/tx"):
        res = post(path, body)
        assert res.status_code == 400 and "read access mode" in error_of(res)["message"]


@pytest.mark.integration
@pytest.mark.parametrize("database, statement", [
    ("system", "CREATE USER intruso SET PASSWORD 'intruso-1234' CHANGE NOT REQUIRED"),
    ("system", "ALTER USER neo4j SET PASSWORD 'otra-clave-1234' CHANGE NOT REQUIRED"),
    ("neo4j", "USE system CALL dbms.killConnections([])"),
    ("neo4j", "SHOW TRANSACTIONS YIELD transactionId AS id TERMINATE TRANSACTIONS id YIELD message RETURN message"),
])
def test_the_console_leaves_users_and_other_peoples_queries_alone(app, database, statement):
    res = post("", {"statement": statement}, database=database)
    assert res.status_code == 403 and error_of(res)["code"] == "Neo.ClientError.Security.Forbidden"


@pytest.mark.integration
def test_the_console_reaches_only_its_graphs_databases(app):
    assert post("", {"statement": "RETURN 1"}, database="otra").status_code == 404
    assert post("", {"statement": "RETURN 1"}, graph="nope").status_code == 404


SPIN = "UNWIND range(1, 50000000000) AS x WITH x WHERE x < 0 RETURN count(*) AS n"


@pytest.mark.integration
def test_a_console_query_has_ten_seconds_whatever_it_asks(app):
    """Over Bolt a client could ask for an hour, or for no limit, and over the Query API when a
    transaction begins (in seconds); here it gets the databases' 10 s."""
    for path, asked in (("", 3600), ("/tx", 3600), ("/tx", 0)):
        t = time.monotonic()
        res = post(path, {"statement": SPIN, "maxExecutionTime": asked})
        took = time.monotonic() - t
        # (a transaction's first statement is answered 202, its error in the body)
        assert error_of(res)["code"] == "Neo.ClientError.Transaction.TransactionTimedOutClientConfiguration", res.text[:200]
        assert 8 < took < 15, took


@pytest.mark.integration
def test_a_visitor_runs_two_queries_at_a_time(app):
    took = {}

    def spin(i):
        t = time.monotonic()
        post("", {"statement": SPIN})
        took[i] = time.monotonic() - t
    threads = [threading.Thread(target=spin, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(round(s / 10) for s in took.values()) == [1, 1, 2]     # the third waited for a turn
