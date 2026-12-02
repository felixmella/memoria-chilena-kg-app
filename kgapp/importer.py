"""CLI: import a graph snapshot into its own Neo4j container, which then serves it read-only.

    python -m kgapp.importer pilot-v3-01
    python -m kgapp.importer corpus-final corpus-final-triples
    python -m kgapp.importer --all

For each graph, in order:
  1. read its snapshot (data/graphs.json says which file) and check that every statement's
     span in its stored text is its sentence; any mismatch stops the import;
  2. replace the container's volume with an empty one and start the container writable;
  3. create the keys and indexes, load every node and relationship, and compare the counts
     with the snapshot's;
  4. restart the container read-only, and check that it refuses a write.

Neo4j cannot create a database read-only, and a read-only setting takes a restart, hence the
two starts. Only this command ever starts a container writable (KG_READ_ONLY=false), and
only for the graph it is loading. It never touches the pipeline's databases: it acts only on
this project's compose services, on their own ports.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

from neo4j import GraphDatabase, Query
from neo4j.exceptions import ClientError, Neo4jError, ServiceUnavailable

from . import config
from .snapshot import KEYS, counts_of, read_snapshot
from .texts import check_offsets

PIPELINE_PORTS = range(7684, 7701)
NODE_BATCH = 2000
REL_BATCH = 5000
# Seconds a statement of the load may take: the databases' own default is the console's
# 10 s (docker-compose.yml), and building the indexes alone may take minutes.
LOAD_TIME = 900.0

# Created before the load: the keys (the load matches relationships' ends on them) and what
# the app's views search and filter on. The full-text indexes fold accents and case.
SCHEMA = [
    "CREATE CONSTRAINT source_key IF NOT EXISTS FOR (n:Source) REQUIRE n.article_id IS UNIQUE",
    "CREATE CONSTRAINT entity_key IF NOT EXISTS FOR (n:Entity) REQUIRE n.key IS UNIQUE",
    "CREATE CONSTRAINT predicate_key IF NOT EXISTS FOR (n:Predicate) REQUIRE n.key IS UNIQUE",
    "CREATE CONSTRAINT statement_key IF NOT EXISTS FOR (n:Statement) REQUIRE n.id IS UNIQUE",
    "CREATE INDEX entity_name IF NOT EXISTS FOR (n:Entity) ON (n.canonical_name)",
    "CREATE INDEX entity_type IF NOT EXISTS FOR (n:Entity) ON (n.type)",
    "CREATE INDEX predicate_label IF NOT EXISTS FOR (n:Predicate) ON (n.label)",
    "CREATE INDEX statement_doc IF NOT EXISTS FOR (n:Statement) ON (n.doc_id)",
    "CREATE INDEX statement_predicate IF NOT EXISTS FOR (n:Statement) ON (n.predicate)",
    "CREATE INDEX statement_time_start IF NOT EXISTS FOR (n:Statement) ON (n.time_start)",
    "CREATE INDEX statement_time_end IF NOT EXISTS FOR (n:Statement) ON (n.time_end)",
    "CREATE INDEX arg_role IF NOT EXISTS FOR ()-[r:ARG]-() ON (r.role)",
    "CREATE INDEX mention_route IF NOT EXISTS FOR ()-[r:MENTIONED_IN]-() ON (r.route)",
    "CREATE FULLTEXT INDEX entity_names IF NOT EXISTS FOR (n:Entity) "
    "ON EACH [n.canonical_name, n.aliases] OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard-folding'}}",
    "CREATE FULLTEXT INDEX mention_names IF NOT EXISTS FOR ()-[r:MENTIONED_IN]-() "
    "ON EACH [r.name, r.forms] OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard-folding'}}",
    "CREATE FULLTEXT INDEX statement_text IF NOT EXISTS FOR (n:Statement) "
    "ON EACH [n.sentence] OPTIONS {indexConfig: {`fulltext.analyzer`: 'standard-folding'}}",
]


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# --- the container -------------------------------------------------------------------------

def compose(*args: str, read_only: bool = True, capture: bool = False) -> str:
    env = {**os.environ, "KG_READ_ONLY": "true" if read_only else "false"}
    cmd = ["docker", "compose", "--profile", "dev", *args]
    res = subprocess.run(cmd, cwd=config.ROOT, env=env, text=True,
                         capture_output=True, encoding="utf-8")
    if res.returncode != 0:
        raise SystemExit(f"`{' '.join(cmd)}` failed:\n{res.stderr.strip()}")
    return res.stdout if capture else ""


def data_volume(service: str) -> str:
    """The Docker name of the volume a service mounts at /data."""
    cfg = json.loads(compose("config", "--format", "json", capture=True))
    for vol in cfg["services"][service].get("volumes", []):
        if vol.get("target") == "/data" and vol.get("type") == "volume":
            return cfg["volumes"][vol["source"]]["name"]
    raise SystemExit(f"{service} has no named volume at /data in docker-compose.yml")


def reset_volume(service: str) -> None:
    volume = data_volume(service)
    compose("rm", "--stop", "--force", service)
    res = subprocess.run(["docker", "volume", "rm", volume], capture_output=True, text=True)
    if res.returncode != 0 and "no such volume" not in res.stderr.lower():
        raise SystemExit(f"Could not remove volume {volume}: {res.stderr.strip()}")


def start(service: str, read_only: bool) -> None:
    compose("up", "--detach", "--no-deps", "--force-recreate", "--wait", service,
            read_only=read_only)


def wait_online(driver, timeout: float = 120) -> None:
    deadline = time.monotonic() + timeout
    while True:
        try:
            rec, _, _ = driver.execute_query(
                "SHOW DATABASE neo4j YIELD currentStatus, statusMessage", database_="system")
            status = rec[0]["currentStatus"]
            if status == "online":
                return
            message = rec[0]["statusMessage"]
        except (ServiceUnavailable, Neo4jError, OSError) as exc:
            status, message = "unreachable", str(exc)
        if time.monotonic() > deadline:
            raise SystemExit(f"Database not online after {timeout:.0f} s: {status} {message}")
        time.sleep(1)


# --- the load ------------------------------------------------------------------------------

def _batches(rows: list, size: int):
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def run(driver, text: str, **params):
    """A statement of the import, with the time it may take."""
    return driver.execute_query(Query(text, timeout=LOAD_TIME), database_="neo4j", **params)


def load(driver, snap: dict) -> None:
    from .snapshot import decode

    for stmt in SCHEMA:
        run(driver, stmt)

    for label, rows in snap["nodes"].items():
        # Labels and keys are interpolated only from the KEYS constant (read_snapshot refuses
        # any other label).
        for batch in _batches(rows, NODE_BATCH):
            run(driver, f"UNWIND $rows AS r CREATE (n:{label}) SET n = r",
                rows=[{k: decode(v) for k, v in r.items()} for r in batch])
        log(f"  {len(rows):>7,} {label}")

    groups: dict[tuple, list] = {}
    for r in snap["relationships"]:
        groups.setdefault((r["type"], r["start"][0], r["end"][0]), []).append(r)
    for (rtype, sl, el), rows in groups.items():
        if sl not in KEYS or el not in KEYS or not rtype.replace("_", "").isalnum():
            raise SystemExit(f"Refusing unexpected relationship {rtype} ({sl} -> {el}).")
        query = (f"UNWIND $rows AS r MATCH (a:{sl} {{{KEYS[sl]}: r.s}}) "
                 f"MATCH (b:{el} {{{KEYS[el]}: r.e}}) CREATE (a)-[x:{rtype}]->(b) SET x = r.p")
        for batch in _batches(rows, REL_BATCH):
            run(driver, query, rows=[
                {"s": r["start"][1], "e": r["end"][1],
                 "p": {k: decode(v) for k, v in r["props"].items()}} for r in batch])
        log(f"  {len(rows):>7,} {rtype} ({sl} -> {el})")

    run(driver, "CALL db.awaitIndexes(600)")


def graph_counts(driver) -> dict[str, int]:
    rec, _, _ = run(driver, "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n")
    counts = {r["label"]: r["n"] for r in rec}
    rec, _, _ = run(driver, "MATCH ()-[r]->() RETURN count(r) AS n")
    counts["relationships"] = rec[0]["n"]
    return counts


def refuses_writes(driver) -> bool:
    try:
        driver.execute_query("CREATE (n:ImportCheck) DELETE n", database_="neo4j")
    except ClientError as exc:
        return "read-only" in str(exc).lower() or "read only" in str(exc).lower()
    return False


# --- the command ---------------------------------------------------------------------------

def import_graph(graph: config.Graph) -> None:
    if graph.bolt_port in PIPELINE_PORTS or graph.http_port in PIPELINE_PORTS:
        raise SystemExit(f"{graph.name}: ports {graph.bolt_port}/{graph.http_port} belong to "
                         "the pipeline's range (7684-7700); this app never uses them.")
    log(f"{graph.name}: reading {graph.snapshot.relative_to(config.ROOT)}")
    snap = read_snapshot(graph.snapshot)
    counts = counts_of(snap)
    if counts != snap["counts"]:
        raise SystemExit(f"{graph.name}: the file holds {counts}, its header says {snap['counts']}")
    if counts != graph.counts:
        raise SystemExit(f"{graph.name}: the file holds {counts}, data/graphs.json says {graph.counts}")

    problems = check_offsets(snap["nodes"]["Statement"], graph.text_root)
    if problems:
        for p in problems[:20]:
            log(f"  offset mismatch: {p}")
        raise SystemExit(f"{graph.name}: {len(problems)} statements do not match their text; "
                         "nothing was imported.")
    log(f"{graph.name}: all {counts['Statement']:,} statements match their sentence in "
        f"{graph.text_root.relative_to(config.ROOT)}")

    log(f"{graph.name}: fresh volume, starting {graph.service} writable")
    reset_volume(graph.service)
    start(graph.service, read_only=False)
    uri = f"bolt://127.0.0.1:{graph.bolt_port}"
    with GraphDatabase.driver(uri, auth=None) as driver:
        wait_online(driver)
        t0 = time.monotonic()
        load(driver, snap)
        now = graph_counts(driver)
        log(f"{graph.name}: loaded in {time.monotonic() - t0:.0f} s: {now}")
        if now != counts:
            raise SystemExit(f"{graph.name}: MISMATCH, the database holds {now}, "
                             f"the snapshot {counts}. The container stays writable for inspection.")

    log(f"{graph.name}: restarting {graph.service} read-only")
    start(graph.service, read_only=True)
    with GraphDatabase.driver(uri, auth=None) as driver:
        wait_online(driver)
        if graph_counts(driver) != counts:
            raise SystemExit(f"{graph.name}: counts changed across the restart")
        if not refuses_writes(driver):
            raise SystemExit(f"{graph.name}: the database accepted a write after the restart; "
                             "it is NOT read-only. Check KG_READ_ONLY in docker-compose.yml.")
    log(f"{graph.name}: done, read-only on bolt://localhost:{graph.bolt_port} (this machine only)")


def main(argv: list[str] | None = None) -> None:
    graphs = config.all_graphs()
    parser = argparse.ArgumentParser(description="Import graph snapshots into their containers")
    parser.add_argument("names", nargs="*", help=f"graphs: {', '.join(graphs)}")
    parser.add_argument("--all", action="store_true", help="every graph that is not dev-only")
    args = parser.parse_args(argv)
    names = [n for n, g in graphs.items() if not g.dev] if args.all else args.names
    if not names:
        parser.error("name at least one graph, or --all")
    unknown = [n for n in names if n not in graphs]
    if unknown:
        parser.error(f"not in config/app.json: {', '.join(unknown)}")
    for name in names:
        import_graph(graphs[name])


if __name__ == "__main__":
    sys.exit(main())
