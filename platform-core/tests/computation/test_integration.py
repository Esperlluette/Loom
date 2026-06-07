"""End-to-end tests for ComputationEngine against a real Neo4j instance.

Requires NEO4J_URL env var or a local Neo4j at bolt://neo4j:password@localhost:7687.
Run with: pytest -m integration tests/computation/test_integration.py
"""
from __future__ import annotations

import os

import pytest
from neomodel import db

from computation.engine import ComputationEngine
from computation.loader import ComputationConfig, SignalConfig
from ontology import configure_neo4j

NEO4J_URL = os.getenv("NEO4J_URL", "bolt://neo4j:password@localhost:7687")

# Use a dedicated label to avoid polluting real data and simplify cleanup.
LABEL = "IntTestStory"
REL = "TEST_RELATED_TO"

COMP = ComputationConfig(
    id="integration_test",
    left=LABEL,
    right=LABEL,
    signals=[
        SignalConfig("keyword_overlap", "title", "title", 0.7),
        SignalConfig("exact", "author", "author", 0.3),
    ],
    threshold=0.4,
    rel=REL,
    rel_properties={"confidence": "<score calculé>"},
    runs_after=[],
)


@pytest.fixture(autouse=True)
def neo4j(request):
    configure_neo4j(NEO4J_URL)
    db.cypher_query(f"MATCH (n:{LABEL}) DETACH DELETE n")
    yield
    db.cypher_query(f"MATCH (n:{LABEL}) DETACH DELETE n")


def _seed(*stories: dict) -> None:
    for s in stories:
        db.cypher_query(
            f"CREATE (n:{LABEL} {{title: $title, author: $author}})",
            {"title": s["title"], "author": s["author"]},
        )


def _rels() -> list[dict]:
    results, _ = db.cypher_query(
        f"MATCH (a:{LABEL})-[r:{REL}]->(b:{LABEL}) "
        "RETURN a.title, b.title, r.confidence"
    )
    return [{"left": r[0], "right": r[1], "confidence": r[2]} for r in results]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.mark.integration
def test_creates_rel_for_overlapping_titles():
    _seed(
        {"title": "Show HN: Rust compiler rocks", "author": "alice"},
        {"title": "Show HN: Rust compiler fast", "author": "bob"},
    )
    ComputationEngine([COMP]).run()

    rels = _rels()
    assert len(rels) >= 1, "Expected at least one RELATED_TO relationship"


@pytest.mark.integration
def test_confidence_is_float_between_zero_and_one():
    _seed(
        {"title": "Show HN: Rust compiler rocks", "author": "alice"},
        {"title": "Show HN: Rust compiler fast", "author": "bob"},
    )
    ComputationEngine([COMP]).run()

    for rel in _rels():
        assert isinstance(rel["confidence"], float)
        assert 0.0 <= rel["confidence"] <= 1.0


@pytest.mark.integration
def test_no_rel_for_unrelated_stories():
    _seed(
        {"title": "Database trends 2026", "author": "alice"},
        {"title": "Ask HN: career advice", "author": "bob"},
    )
    ComputationEngine([COMP]).run()

    assert _rels() == []


@pytest.mark.integration
def test_no_self_loop():
    _seed({"title": "Show HN: my project", "author": "alice"})
    ComputationEngine([COMP]).run()

    results, _ = db.cypher_query(
        f"MATCH (a:{LABEL})-[r:{REL}]->(a) RETURN count(r)"
    )
    assert results[0][0] == 0


@pytest.mark.integration
def test_rel_is_idempotent():
    _seed(
        {"title": "Show HN: Rust compiler rocks", "author": "alice"},
        {"title": "Show HN: Rust compiler fast", "author": "bob"},
    )
    ComputationEngine([COMP]).run()
    ComputationEngine([COMP]).run()

    rels = _rels()
    # MERGE guarantees no duplicates
    titles = [(r["left"], r["right"]) for r in rels]
    assert len(titles) == len(set(titles))


@pytest.mark.integration
def test_same_author_boosts_score_above_threshold():
    # keyword_overlap("my python lib", "my go lib") = {my, lib} / {my, python, lib, go} = 2/4 = 0.5
    # exact("eve", "eve") = 1.0
    # score = (0.5 * 0.7 + 1.0 * 0.3) / 1.0 = 0.65 ≥ 0.4
    _seed(
        {"title": "my python lib", "author": "eve"},
        {"title": "my go lib", "author": "eve"},
    )
    ComputationEngine([COMP]).run()

    rels = _rels()
    assert len(rels) >= 1
    assert any(pytest.approx(r["confidence"], abs=0.01) == 0.65 for r in rels)


@pytest.mark.integration
def test_runs_after_skips_when_source_not_completed():
    comp = ComputationConfig(
        **{**COMP.__dict__, "runs_after": ["missing_source"]}
    )
    _seed(
        {"title": "Show HN: Rust compiler rocks", "author": "alice"},
        {"title": "Show HN: Rust compiler fast", "author": "bob"},
    )
    ComputationEngine([comp]).run(completed_sources={"other_source"})

    assert _rels() == []
