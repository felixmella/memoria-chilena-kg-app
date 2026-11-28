"""The served database refuses what it must refuse. Runs against the pilot's container,
imported and serving (python -m kgapp.importer pilot-v3-01); skipped if it is not up."""

import pytest
from neo4j import READ_ACCESS, WRITE_ACCESS, GraphDatabase
from neo4j.exceptions import ClientError, ServiceUnavailable

from kgapp import config, examples

pytestmark = pytest.mark.integration
PILOT = config.all_graphs()["pilot-v3-01"]


@pytest.fixture(scope="module")
def driver():
    d = GraphDatabase.driver(f"bolt://127.0.0.1:{PILOT.bolt_port}", auth=None, connection_timeout=2)
    try:
        d.verify_connectivity()
        d.execute_query("MATCH (n) RETURN count(n) LIMIT 1", database_="neo4j")
    except (ServiceUnavailable, ClientError, OSError) as exc:
        d.close()
        pytest.skip(f"the pilot's database is not serving: {exc}")
    yield d
    d.close()


def run(driver, query, mode=WRITE_ACCESS):
    with driver.session(database="neo4j", default_access_mode=mode) as s:
        return list(s.run(query))


def test_holds_the_pilot(driver):
    rows = run(driver, "MATCH (n) RETURN labels(n)[0] AS l, count(*) AS n", READ_ACCESS)
    assert {r["l"]: r["n"] for r in rows} == {k: v for k, v in PILOT.counts.items() if k != "relationships"}


@pytest.mark.parametrize("query", [
    "CREATE (n:Intruso) RETURN n",
    "MATCH (s:Source) SET s.title = 'x'",
    "MATCH (n) DETACH DELETE n",
    "CREATE INDEX intruso FOR (n:Intruso) ON (n.x)",
])
def test_writes_are_refused_even_in_write_mode(driver, query):
    with pytest.raises(ClientError, match="(?i)read-only|read only"):
        run(driver, query)


@pytest.mark.parametrize("query", [
    "LOAD CSV FROM 'https://example.com/x.csv' AS r RETURN r",
    "LOAD CSV FROM 'file:///etc/passwd' AS r RETURN r",
])
def test_load_csv_reaches_neither_network_nor_files(driver, query):
    with pytest.raises(ClientError):
        run(driver, query, READ_ACCESS)


@pytest.mark.parametrize("proc", ["apoc.load.json", "apoc.cypher.run", "apoc.export.json.all", "apoc.periodic.list"])
def test_apoc_is_limited_to_virtual_graphs(driver, proc):
    with pytest.raises(ClientError, match="ProcedureNotFound|no procedure"):
        run(driver, f"CALL {proc}()", READ_ACCESS)


def test_every_example_is_valid_cypher_here(driver):
    # The pilot holds 4 minisites, so most examples return little, but each must run.
    for e in examples.load():
        run(driver, e["query"], READ_ACCESS)
