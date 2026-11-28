"""Read-only access to the graphs, for the app server's own queries.

Every query runs in a read transaction with a timeout, against a database that is itself
read-only (docker-compose.yml): the server could not write even by mistake.
"""

from __future__ import annotations

import threading

from neo4j import READ_ACCESS, GraphDatabase, unit_of_work

from . import config

_drivers: dict[str, object] = {}
_lock = threading.Lock()


def driver(graph: config.Graph):
    with _lock:
        if graph.name not in _drivers:
            _drivers[graph.name] = GraphDatabase.driver(
                graph.bolt_uri(), auth=None, connection_timeout=3.0,
                max_connection_pool_size=20)
        return _drivers[graph.name]


def read(graph: config.Graph, query: str, params: dict | None = None,
         timeout: float = 10.0) -> list[dict]:
    @unit_of_work(timeout=timeout)
    def work(tx):
        return [record.data() for record in tx.run(query, params or {})]

    with driver(graph).session(database="neo4j", default_access_mode=READ_ACCESS) as session:
        return session.execute_read(work)


def close_all() -> None:
    with _lock:
        for d in _drivers.values():
            d.close()
        _drivers.clear()
