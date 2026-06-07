from __future__ import annotations

from unittest.mock import MagicMock, call, patch

import pytest

from computation.engine import ComputationEngine
from computation.loader import ComputationConfig, SignalConfig


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _Node:
    """Minimal stand-in for neo4j.graph.Node."""
    def __init__(self, props: dict) -> None:
        self._props = props

    def items(self):
        return self._props.items()


def _comp(
    *,
    left: str = "Story",
    right: str = "Story",
    signals: list[SignalConfig] | None = None,
    threshold: float = 0.4,
    rel: str = "RELATED_TO",
    rel_properties: dict | None = None,
    runs_after: list[str] | None = None,
) -> ComputationConfig:
    return ComputationConfig(
        id="test_comp",
        left=left,
        right=right,
        signals=signals or [
            SignalConfig("keyword_overlap", "title", "title", 0.7),
            SignalConfig("exact", "author", "author", 0.3),
        ],
        threshold=threshold,
        rel=rel,
        rel_properties=rel_properties if rel_properties is not None else {"confidence": "<score>"},
        runs_after=runs_after or [],
    )


def _make_fetch_side_effect(left_rows, right_rows, merge_result=None):
    """Return a side_effect list: fetch_left, fetch_right, then N merge calls."""
    fetch_left = ([(props["_id"], _Node({k: v for k, v in props.items() if k != "_id"})) for props in left_rows], None)
    fetch_right = ([(props["_id"], _Node({k: v for k, v in props.items() if k != "_id"})) for props in right_rows], None)
    return [fetch_left, fetch_right] + [([], None)] * 20  # enough for any merge calls


# ---------------------------------------------------------------------------
# Score computation (pure logic, no db needed)
# ---------------------------------------------------------------------------

class TestComputeScore:
    def setup_method(self):
        self.engine = ComputationEngine([])

    def test_full_overlap_full_score(self):
        signals = [SignalConfig("keyword_overlap", "title", "title", 1.0)]
        score = self.engine._compute_score(
            {"title": "show hn rust"},
            {"title": "show hn rust"},
            signals,
            total_weight=1.0,
        )
        assert score == pytest.approx(1.0)

    def test_weighted_combination(self):
        # keyword_overlap = 0.5, exact = 1.0, weights = 0.7 + 0.3 = 1.0
        signals = [
            SignalConfig("keyword_overlap", "title", "title", 0.7),
            SignalConfig("exact", "author", "author", 0.3),
        ]
        score = self.engine._compute_score(
            {"title": "my python project", "author": "alice"},
            {"title": "my go project", "author": "alice"},
            signals,
            total_weight=1.0,
        )
        # keyword_overlap("my python project", "my go project") = 2/4 = 0.5
        # exact("alice", "alice") = 1.0
        # score = (0.5 * 0.7 + 1.0 * 0.3) / 1.0 = 0.65
        assert score == pytest.approx(0.65)

    def test_zero_total_weight_returns_zero(self):
        score = self.engine._compute_score({}, {}, [], total_weight=0.0)
        assert score == 0.0

    def test_unknown_signal_type_ignored(self):
        signals = [SignalConfig("nonexistent", "a", "b", 1.0)]
        score = self.engine._compute_score({"a": "x"}, {"b": "x"}, signals, total_weight=1.0)
        assert score == 0.0


# ---------------------------------------------------------------------------
# run() — relationship creation
# ---------------------------------------------------------------------------

class TestRunRelationships:
    @patch("computation.engine.db")
    def test_creates_rel_above_threshold(self, mock_db):
        # Two stories with full title overlap → score = 1.0 ≥ 0.4
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[{"_id": 1, "title": "show hn rust", "author": "alice"}],
            right_rows=[{"_id": 2, "title": "show hn rust", "author": "bob"}],
        )
        ComputationEngine([_comp()]).run()

        merge_calls = [c for c in mock_db.cypher_query.call_args_list if "MERGE" in c[0][0]]
        assert len(merge_calls) == 1

    @patch("computation.engine.db")
    def test_no_rel_below_threshold(self, mock_db):
        # No word overlap, different authors → score = 0.0 < 0.4
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[{"_id": 1, "title": "database trends", "author": "alice"}],
            right_rows=[{"_id": 2, "title": "career advice", "author": "bob"}],
        )
        ComputationEngine([_comp()]).run()

        merge_calls = [c for c in mock_db.cypher_query.call_args_list if "MERGE" in c[0][0]]
        assert len(merge_calls) == 0

    @patch("computation.engine.db")
    def test_self_match_skipped(self, mock_db):
        # Same node on both sides (id=1 on left and right)
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[{"_id": 1, "title": "show hn rust", "author": "alice"}],
            right_rows=[{"_id": 1, "title": "show hn rust", "author": "alice"}],
        )
        ComputationEngine([_comp()]).run()

        merge_calls = [c for c in mock_db.cypher_query.call_args_list if "MERGE" in c[0][0]]
        assert len(merge_calls) == 0

    @patch("computation.engine.db")
    def test_placeholder_replaced_by_score(self, mock_db):
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[{"_id": 1, "title": "show hn rust", "author": "alice"}],
            right_rows=[{"_id": 2, "title": "show hn rust", "author": "alice"}],
        )
        ComputationEngine([_comp(rel_properties={"confidence": "<score calculé>"})]).run()

        merge_call = next(
            c for c in mock_db.cypher_query.call_args_list if "MERGE" in c[0][0]
        )
        props = merge_call[0][1]["props"]
        assert isinstance(props["confidence"], float)
        assert 0.0 <= props["confidence"] <= 1.0

    @patch("computation.engine.db")
    def test_literal_property_kept_as_is(self, mock_db):
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[{"_id": 1, "title": "show hn rust", "author": "alice"}],
            right_rows=[{"_id": 2, "title": "show hn rust", "author": "alice"}],
        )
        ComputationEngine([_comp(rel_properties={"source": "computation"})]).run()

        merge_call = next(
            c for c in mock_db.cypher_query.call_args_list if "MERGE" in c[0][0]
        )
        assert merge_call[0][1]["props"]["source"] == "computation"

    @patch("computation.engine.db")
    def test_empty_left_nodes_skips_merge(self, mock_db):
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[],
            right_rows=[{"_id": 1, "title": "show hn rust", "author": "alice"}],
        )
        ComputationEngine([_comp()]).run()

        merge_calls = [c for c in mock_db.cypher_query.call_args_list if "MERGE" in c[0][0]]
        assert len(merge_calls) == 0


# ---------------------------------------------------------------------------
# run() — runs_after filtering
# ---------------------------------------------------------------------------

class TestRunsAfterFilter:
    @patch("computation.engine.db")
    def test_skipped_when_dep_not_completed(self, mock_db):
        comp = _comp(runs_after=["source_a"])
        ComputationEngine([comp]).run(completed_sources={"source_b"})
        mock_db.cypher_query.assert_not_called()

    @patch("computation.engine.db")
    def test_runs_when_all_deps_completed(self, mock_db):
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[],
            right_rows=[],
        )
        comp = _comp(runs_after=["source_a", "source_b"])
        ComputationEngine([comp]).run(completed_sources={"source_a", "source_b"})
        assert mock_db.cypher_query.call_count >= 2  # at least 2 fetch calls

    @patch("computation.engine.db")
    def test_runs_when_no_deps_declared(self, mock_db):
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[],
            right_rows=[],
        )
        comp = _comp(runs_after=[])
        ComputationEngine([comp]).run(completed_sources=set())
        assert mock_db.cypher_query.call_count >= 2

    @patch("computation.engine.db")
    def test_runs_when_completed_sources_none(self, mock_db):
        # None = no tracking → run unconditionally
        mock_db.cypher_query.side_effect = _make_fetch_side_effect(
            left_rows=[],
            right_rows=[],
        )
        comp = _comp(runs_after=["source_a"])
        ComputationEngine([comp]).run(completed_sources=None)
        assert mock_db.cypher_query.call_count >= 2
