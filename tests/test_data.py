"""The inputs as the app reads them: catalogue, configuration, snapshots, texts, offsets."""

from pathlib import Path

import pytest

from kgapp import config, sources
from kgapp.snapshot import KEYS, counts_of, decode, read_snapshot
from kgapp.texts import check_offsets, read_text, text_path, warm

PILOT = config.all_graphs()["pilot-v3-01"]


@pytest.fixture(scope="module")
def pilot_snapshot():
    return read_snapshot(PILOT.snapshot)


def test_every_configured_graph_is_catalogued_with_its_files():
    for graph in config.all_graphs().values():
        assert graph.snapshot.is_file(), graph.name
        assert graph.text_root.is_dir(), graph.name
        assert 7701 <= graph.bolt_port and 7701 <= graph.http_port, "pipeline ports are 7684-7700"


def test_dev_graphs_are_offered_only_in_dev_mode(monkeypatch):
    monkeypatch.delenv("KG_DEV", raising=False)
    assert "pilot-v3-01" not in config.served_graphs()
    assert config.default_graph() == "corpus-final"
    monkeypatch.setenv("KG_DEV", "1")
    assert "pilot-v3-01" in config.served_graphs()


def test_pilot_snapshot_reads_and_matches_the_catalogue(pilot_snapshot):
    assert set(pilot_snapshot["nodes"]) <= set(KEYS)
    assert counts_of(pilot_snapshot) == pilot_snapshot["counts"] == PILOT.counts


def test_dates_come_back_as_dates():
    import datetime as dt
    assert decode({"$date": "1924-01-01"}) == dt.date(1924, 1, 1)
    assert decode([{"$date": "1810-09-18"}, "x"]) == [dt.date(1810, 9, 18), "x"]


def test_pilot_offsets_match_with_universal_newlines(pilot_snapshot):
    # The pilot's texts have CRLF line ends; offsets count them as one character.
    statements = pilot_snapshot["nodes"]["Statement"]
    assert any(b"\r\n" in (PILOT.text_root / f"{s['doc_id']}.txt").read_bytes() for s in statements[:20])
    assert check_offsets(statements, PILOT.text_root) == []


def test_a_wrong_offset_is_reported(pilot_snapshot):
    st = dict(pilot_snapshot["nodes"]["Statement"][0])
    st["char_start"] += 1
    problems = check_offsets([st], PILOT.text_root)
    assert len(problems) == 1 and st["id"] in problems[0]


def test_doc_ids_cannot_leave_the_text_root():
    with pytest.raises(ValueError):
        text_path(Path(sources.TEXT_ROOT), "../manifest")


def test_corpus_sources_and_their_texts():
    listing = sources.list_sources()
    assert len(listing["minisites"]) == 991
    titles = [sources.fold(m["title"]) for m in listing["minisites"]]
    assert titles == sorted(titles)
    doc = sources.get_source("Pedro Aguirre Cerda (1879-1941)")
    assert [p["part"] for p in doc["parts"]] == ["presentacion", "cronologia"]
    chronology = doc["parts"][1]["text"]
    # The sentence of corpus-final's statement s_f5f78d8c7897, by its offsets (the home page's example).
    assert chronology[380:461] == ("1924\nEs nombrado ministro del Interior por el Presidente "
                                   "Arturo Alessandri Palma.")
    assert sources.get_source("No existe") is None


def test_texts_are_read_once_and_can_be_read_ahead(tmp_path):
    (tmp_path / "A. B. (1900-1950).txt").write_bytes(b"uno\r\ndos")
    (tmp_path / "A. B. (1900-1950)_Chronology.txt").write_bytes(b"1900\ntres")
    assert warm(tmp_path) == 2
    (tmp_path / "A. B. (1900-1950).txt").unlink()                 # read ahead: the file is not opened again
    assert read_text(tmp_path, "A. B. (1900-1950)") == "uno\ndos"  # line ends as the offsets count them
    assert read_text(tmp_path, "A. B. (1900-1950)_Chronology") == "1900\ntres"
    with pytest.raises(ValueError):
        read_text(tmp_path, "../outside")


def test_fold_ignores_accents_and_case():
    assert sources.fold("Ibáñez del CAMPO") == "ibanez del campo"
    assert read_text(sources.TEXT_ROOT, "Pedro Aguirre Cerda (1879-1941)").startswith(
        sources.get_source("Pedro Aguirre Cerda (1879-1941)")["parts"][0]["text"][:40])
