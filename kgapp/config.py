"""Where everything is, and which graphs this application serves.

Two files describe a graph: its entry in `data/graphs.json` (the pipeline's catalogue: file,
text root, counts, description), and its entry in `config/app.json` (how this app serves it:
container, ports, the name the interface gives it). A graph is served only if it has both.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CATALOGUE = DATA / "graphs.json"
APP_CONFIG = ROOT / "config" / "app.json"
CORPUS = DATA / "corpus"
WEB_DIST = ROOT / "web" / "dist"


def dev_mode() -> bool:
    return os.environ.get("KG_DEV", "") not in ("", "0", "false")


def neo4j_host() -> str:
    """Where the app server reaches the databases: localhost when it runs on the host, the
    compose service names when it runs in a container (KG_NEO4J_HOST=service)."""
    return os.environ.get("KG_NEO4J_HOST", "127.0.0.1")


@dataclass(frozen=True)
class Graph:
    name: str
    label: str
    summary: str
    service: str
    bolt_port: int
    http_port: int
    dev: bool
    catalogue: dict = field(repr=False, hash=False, compare=False)

    @property
    def snapshot(self) -> Path:
        return ROOT / self.catalogue["file"]

    @property
    def text_root(self) -> Path:
        return ROOT / self.catalogue["text_root"]

    @property
    def counts(self) -> dict:
        return self.catalogue.get("counts", {})

    def bolt_uri(self) -> str:
        host = neo4j_host()
        port = 7687 if host == "service" else self.bolt_port
        return f"bolt://{self.service if host == 'service' else host}:{port}"

    def http_base(self) -> str:
        host = neo4j_host()
        if host == "service":
            return f"http://{self.service}:7474"
        return f"http://{host}:{self.http_port}"


def read_catalogue(path: Path = CATALOGUE) -> dict[str, dict]:
    with open(path, encoding="utf-8") as f:
        return {g["name"]: g for g in json.load(f)["graphs"]}


@lru_cache(maxsize=1)
def app_config() -> dict:
    with open(APP_CONFIG, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def all_graphs() -> dict[str, Graph]:
    """Every graph configured here and present in the catalogue, dev ones included (the
    importer needs them all)."""
    catalogue = read_catalogue()
    graphs = {}
    for g in app_config()["graphs"]:
        if g["name"] not in catalogue:
            raise SystemExit(f"config/app.json serves {g['name']!r}, which data/graphs.json "
                             "does not list.")
        graphs[g["name"]] = Graph(
            name=g["name"], label=g["label"], summary=g.get("summary", ""),
            service=g["service"], bolt_port=g["bolt_port"], http_port=g["http_port"],
            dev=bool(g.get("dev", False)), catalogue=catalogue[g["name"]])
    return graphs


def served_graphs() -> dict[str, Graph]:
    """The graphs the interface offers: all but the dev ones, unless in dev mode."""
    return {n: g for n, g in all_graphs().items() if dev_mode() or not g.dev}


def default_graph() -> str:
    served = served_graphs()
    name = app_config().get("default_graph")
    return name if name in served else next(iter(served))
