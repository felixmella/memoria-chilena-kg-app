"""A graph snapshot in the compact form the explorer's design prototype reads.

    python docs/explorer/prototype/export.py <snapshot.json.gz> <out.json>

Everything the prototype draws comes from here: the entities (display name, type, aliases,
one description), the statements (arguments with their roles, literals, time, unit) and the
units' texts. build.py calls export() itself; the command is for working on the template.
"""
from __future__ import annotations

import collections
import gzip
import json
import re
import sys
from pathlib import Path


def year(value):
    if isinstance(value, dict):
        value = value.get("$date")
    m = re.match(r"(-?\d{1,4})-(\d\d)-(\d\d)", str(value or ""))
    return [int(m.group(1)), int(m.group(2)), int(m.group(3))] if m else None


def export(snapshot: Path) -> dict:
    snap = json.load(gzip.open(snapshot, "rt", encoding="utf-8"))
    nodes, rels = snap["nodes"], snap["relationships"]

    sources = sorted(nodes["Source"], key=lambda s: s["article_id"])
    src_index = {s["article_id"]: i for i, s in enumerate(sources)}

    st_src, st_pred = {}, {}
    names = collections.defaultdict(collections.Counter)
    descr, mentioned = {}, collections.defaultdict(set)
    for r in rels:
        if r["type"] == "FROM":
            st_src[r["start"][1]] = r["end"][1]
        elif r["type"] == "HAS_PREDICATE":
            st_pred[r["start"][1]] = r["end"][1]
        elif r["type"] == "MENTIONED_IN":
            p = r.get("props") or {}
            key = r["start"][1]
            if p.get("name"):
                names[key][p["name"]] += 1
            if p.get("description") and len(p["description"]) > len(descr.get(key, "")):
                descr[key] = p["description"]
            mentioned[key].add(r["end"][1])

    preds = sorted(nodes["Predicate"], key=lambda p: p["key"])
    pred_index = {p["key"]: i for i, p in enumerate(preds)}

    ent_index, entities = {}, []
    for e in sorted(nodes["Entity"], key=lambda e: e["key"]):
        canonical = e.get("canonical_name") or e["key"]
        # The display name is the name most mentions use; ties go to the canonical name.
        counts = names[e["key"]]
        best = max(counts.values(), default=0)
        display = canonical if counts.get(canonical, 0) == best or not counts else \
            sorted(n for n, c in counts.items() if c == best)[0]
        aliases = sorted({a for a in (e.get("aliases") or []) if a and a != display} | ({canonical} - {display}))
        ent_index[e["key"]] = len(entities)
        entities.append({"k": e["key"], "n": display, "t": e.get("type") or "OTHER", "a": aliases,
                         "d": (descr.get(e["key"]) or "")[:160], "m": len(mentioned[e["key"]])})

    units, unit_index = [], {}
    statements = []
    for s in nodes["Statement"]:
        ukey = (s["doc_id"], s["sentence_index"])
        if ukey not in unit_index:
            unit_index[ukey] = len(units)
            units.append([src_index[st_src[s["id"]]], 1 if s["doc_part"] == "cronologia" else 0,
                          s["char_start"], s["char_end"], s["sentence"]])
        args = []
        for a in json.loads(s.get("args_json") or "[]"):
            if "entity" in a and a["entity"] in ent_index:
                args.append([a["role"], ent_index[a["entity"]], a.get("name") or ""])
            else:
                args.append([a["role"], -1, a.get("literal") or a.get("name") or ""])
        statements.append({
            "id": s["id"], "p": s.get("predicate") or "", "pt": s.get("predicate_text") or "",
            "pc": pred_index.get(st_pred.get(s["id"]), -1), "a": args,
            "tv": s.get("time_value"), "tk": s.get("time_kind"), "ts": year(s.get("time_start")),
            "te": year(s.get("time_end")), "tx": 1 if s.get("time_explicit") else 0,
            "u": unit_index[ukey], "c": s.get("confidence"), "no": s.get("notes") or "",
            "an": s.get("anomalies") or [],
        })

    return {
        "snapshot": snapshot.name, "counts": snap.get("counts", {}),
        "sources": [[s["article_id"], s.get("title") or s["article_id"], s.get("url") or ""] for s in sources],
        "predicates": [[p.get("label") or "", p.get("definition") or "", p.get("n_statements") or 0,
                        len(p.get("members") or [])] for p in preds],
        "entities": entities, "units": units, "statements": statements,
    }


if __name__ == "__main__":
    data = export(Path(sys.argv[1]))
    out = Path(sys.argv[2])
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    out.write_text(text, encoding="utf-8")
    print(f"{out}: {len(text.encode('utf-8')) / 1e6:.1f} MB; {len(data['entities'])} entities, "
          f"{len(data['statements'])} statements, {len(data['units'])} units")
