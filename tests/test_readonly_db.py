"""Every served database refuses what it must refuse, whoever connects: writes (even in write
access mode), administration commands, outward-reaching LOAD CSV, and APOC beyond the virtual
graphs. Runs against each graph's container that is up (the corpus graphs, and the pilot
with `docker compose --profile dev up -d`); a graph whose container is down is skipped.

Every probe is harmless if it were accepted: administration commands name a database that
does not exist, and the writes are refused before they touch anything. The last test, on the
pilot only, runs a query that nothing stops, and checks that the health check restarts its
database (docker-compose.yml): the pilot is down for some seconds.

Connected directly, as here, a client can do more than a visitor: ask for a longer time than
the server's, write the system database's users, see and stop other people's queries. Visitors
reach the databases only through the app, which refuses those (tests/test_console.py).
"""

import subprocess
import threading
import time

import pytest
from neo4j import READ_ACCESS, WRITE_ACCESS, GraphDatabase
from neo4j.exceptions import ClientError, ServiceUnavailable

from kgapp import config, examples

pytestmark = pytest.mark.integration
GRAPHS = config.all_graphs()


@pytest.fixture(scope="module", params=sorted(GRAPHS))
def served(request):
    graph = GRAPHS[request.param]
    d = GraphDatabase.driver(f"bolt://127.0.0.1:{graph.bolt_port}", auth=None, connection_timeout=2)
    try:
        d.verify_connectivity()
        d.execute_query("MATCH (n) RETURN count(n) LIMIT 1", database_="neo4j")
    except (ServiceUnavailable, ClientError, OSError) as exc:
        d.close()
        pytest.skip(f"{graph.name}'s database is not serving: {exc}")
    yield graph, d
    d.close()


def run(driver, query, mode=WRITE_ACCESS, database="neo4j"):
    with driver.session(database=database, default_access_mode=mode) as s:
        return list(s.run(query))


def test_holds_its_graph(served):
    graph, d = served
    rows = run(d, "MATCH (n) RETURN labels(n)[0] AS l, count(*) AS n", READ_ACCESS)
    assert {r["l"]: r["n"] for r in rows} == {k: v for k, v in graph.counts.items() if k != "relationships"}


WRITES = [
    "CREATE (n:Intruso) RETURN n",
    "MERGE (n:Intruso {x: 1}) RETURN n",
    "MATCH (s:Source) WITH s LIMIT 1 SET s.title = 'x'",
    "MATCH (n:Source) WITH n LIMIT 1 DETACH DELETE n",
    "CREATE INDEX intruso FOR (n:Intruso) ON (n.x)",
    "CALL db.createLabel('Intruso')",
]


def test_writes_are_refused_even_in_write_mode(served):
    _, d = served
    for query in WRITES:
        with pytest.raises(ClientError, match="(?i)read-only|read only"):
            run(d, query)


ADMINISTRATION = [
    "ALTER DATABASE nope SET ACCESS READ WRITE",
    "CREATE DATABASE nope",
    "CREATE OR REPLACE DATABASE nope",
    "DROP DATABASE nope",
    "STOP DATABASE nope",
]


def test_administration_commands_are_unsupported(served):
    _, d = served
    for query in ADMINISTRATION:
        with pytest.raises(ClientError, match="Unsupported administration command"):
            run(d, query, database="system")


def test_settings_cannot_be_changed(served):
    _, d = served
    with pytest.raises(ClientError, match="no procedure"):
        run(d, "CALL dbms.setConfigValue('db.transaction.timeout', '30s')")


@pytest.mark.parametrize("query", [
    "LOAD CSV FROM 'https://example.com/x.csv' AS r RETURN r",
    "LOAD CSV FROM 'file:///etc/passwd' AS r RETURN r",
])
def test_load_csv_reaches_neither_network_nor_files(served, query):
    _, d = served
    with pytest.raises(ClientError):
        run(d, query, READ_ACCESS)


@pytest.mark.parametrize("proc", ["apoc.load.json", "apoc.cypher.run", "apoc.export.json.all",
                                  "apoc.periodic.list", "apoc.create.node"])
def test_apoc_is_limited_to_virtual_graphs(served, proc):
    _, d = served
    with pytest.raises(ClientError, match="ProcedureNotFound|no procedure"):
        run(d, f"CALL {proc}()", READ_ACCESS)


def test_every_example_is_valid_cypher_here(served):
    graph, d = served
    if graph.name != "pilot-v3-01":
        pytest.skip("checked on the pilot, where it is fast; the corpus graphs ran them on 2026-11-27")
    for e in examples.load():
        run(d, e["query"], READ_ACCESS)


def container(graph, field):
    return subprocess.run(["docker", "inspect", "-f", "{{" + field + "}}", f"kgapp-{graph.service}"],
                          capture_output=True, text=True, check=True).stdout.strip()


def test_a_query_nothing_stops_restarts_its_database(served):
    """A loop inside one expression ignores its timeout and termination (measured on
    2026-12-02): the health check stops Neo4j once a query has run for 20 s, and Docker starts
    it again, with its graph."""
    graph, _ = served
    if graph.name != "pilot-v3-01":
        pytest.skip("on the pilot only: it takes its database down for some seconds")
    restarts = int(container(graph, ".RestartCount"))

    def loop():
        with GraphDatabase.driver(f"bolt://127.0.0.1:{graph.bolt_port}", auth=None) as own:
            try:
                run(own, "RETURN size([x IN range(1, 50000000000) WHERE x < 0]) AS n", READ_ACCESS)
            except Exception:  # noqa: BLE001 (its database is stopped under it)
                pass
    threading.Thread(target=loop, daemon=True).start()
    deadline = time.monotonic() + 60
    while int(container(graph, ".RestartCount")) == restarts:
        assert time.monotonic() < deadline, "the database was not restarted within 60 s"
        time.sleep(2)
    deadline = time.monotonic() + 120
    while container(graph, ".State.Health.Status") != "healthy":
        assert time.monotonic() < deadline, "the database did not come back within 120 s"
        time.sleep(2)
    with GraphDatabase.driver(f"bolt://127.0.0.1:{graph.bolt_port}", auth=None) as fresh:
        test_holds_its_graph((graph, fresh))
