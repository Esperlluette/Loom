from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from computation.loader import ComputationConfig, SignalConfig, load_computation, load_computations


def _write(directory: Path, name: str, data: dict) -> Path:
    path = directory / name
    path.write_text(yaml.dump(data))
    return path


def _minimal_yaml() -> dict:
    return {
        "id": "test_comp",
        "match": {
            "left": "Story",
            "right": "Repo",
            "signals": [
                {"type": "exact", "left_field": "author", "right_field": "owner", "weight": 0.6},
                {"type": "keyword_overlap", "left_field": "title", "right_field": "name", "weight": 0.4},
            ],
            "threshold": 0.5,
        },
        "creates": {
            "rel": "LINKED_TO",
            "properties": {"confidence": "<score calculé>"},
        },
    }


class TestLoadComputation:
    def test_loads_id_and_labels(self, tmp_path):
        path = _write(tmp_path, "c.yaml", _minimal_yaml())
        comp = load_computation(path)
        assert comp.id == "test_comp"
        assert comp.left == "Story"
        assert comp.right == "Repo"

    def test_loads_signals(self, tmp_path):
        path = _write(tmp_path, "c.yaml", _minimal_yaml())
        comp = load_computation(path)
        assert len(comp.signals) == 2
        assert comp.signals[0] == SignalConfig("exact", "author", "owner", 0.6)
        assert comp.signals[1] == SignalConfig("keyword_overlap", "title", "name", 0.4)

    def test_loads_threshold_and_rel(self, tmp_path):
        path = _write(tmp_path, "c.yaml", _minimal_yaml())
        comp = load_computation(path)
        assert comp.threshold == 0.5
        assert comp.rel == "LINKED_TO"
        assert comp.rel_properties == {"confidence": "<score calculé>"}

    def test_runs_after_defaults_to_empty(self, tmp_path):
        path = _write(tmp_path, "c.yaml", _minimal_yaml())
        comp = load_computation(path)
        assert comp.runs_after == []

    def test_runs_after_loaded(self, tmp_path):
        data = _minimal_yaml()
        data["runs_after"] = ["source_a", "source_b"]
        path = _write(tmp_path, "c.yaml", data)
        comp = load_computation(path)
        assert comp.runs_after == ["source_a", "source_b"]

    def test_empty_properties(self, tmp_path):
        data = _minimal_yaml()
        data["creates"] = {"rel": "LINKED_TO"}
        path = _write(tmp_path, "c.yaml", data)
        comp = load_computation(path)
        assert comp.rel_properties == {}


class TestLoadComputations:
    def test_empty_directory_returns_empty_list(self, tmp_path):
        assert load_computations(tmp_path) == []

    def test_nonexistent_directory_returns_empty_list(self, tmp_path):
        assert load_computations(tmp_path / "missing") == []

    def test_loads_all_yaml_files(self, tmp_path):
        data = _minimal_yaml()
        for name, cid in [("a.yaml", "comp_a"), ("b.yaml", "comp_b")]:
            data["id"] = cid
            _write(tmp_path, name, dict(data))
        comps = load_computations(tmp_path)
        assert len(comps) == 2
        assert {c.id for c in comps} == {"comp_a", "comp_b"}

    def test_ignores_non_yaml_files(self, tmp_path):
        (tmp_path / "readme.txt").write_text("ignored")
        _write(tmp_path, "c.yaml", _minimal_yaml())
        comps = load_computations(tmp_path)
        assert len(comps) == 1
