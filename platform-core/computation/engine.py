from __future__ import annotations

import logging
import re

from neomodel import db

from .loader import ComputationConfig, SignalConfig
from .signals import SIGNAL_REGISTRY

logger = logging.getLogger(__name__)

_PLACEHOLDER_RE = re.compile(r"^<.+>$")


class ComputationEngine:
    def __init__(self, computations: list[ComputationConfig]) -> None:
        self._computations = computations

    def run(self, completed_sources: set[str] | None = None) -> None:
        for comp in self._computations:
            if comp.runs_after and completed_sources is not None:
                missing = set(comp.runs_after) - completed_sources
                if missing:
                    logger.info(
                        "Computation '%s' ignorée — sources non terminées : %s",
                        comp.id,
                        missing,
                    )
                    continue
            logger.info(
                "Computation '%s' en cours (%s × %s)...", comp.id, comp.left, comp.right
            )
            try:
                self._run_one(comp)
            except Exception as exc:
                logger.error("Computation '%s' échouée : %s", comp.id, exc)

    def _run_one(self, comp: ComputationConfig) -> None:
        left_nodes = self._fetch_nodes(comp.left)
        right_nodes = self._fetch_nodes(comp.right)

        if not left_nodes or not right_nodes:
            logger.info("Computation '%s' : aucun nœud trouvé", comp.id)
            return

        total_weight = sum(s.weight for s in comp.signals)
        rel_count = 0

        for left in left_nodes:
            for right in right_nodes:
                if left["_id"] == right["_id"]:
                    continue
                score = self._compute_score(left, right, comp.signals, total_weight)
                if score >= comp.threshold:
                    self._merge_rel(left["_id"], right["_id"], comp, score)
                    rel_count += 1

        logger.info(
            "Computation '%s' terminée : %d relation(s) créée(s)", comp.id, rel_count
        )

    def _fetch_nodes(self, label: str) -> list[dict]:
        query = f"MATCH (n:{label}) RETURN id(n), n"
        results, _ = db.cypher_query(query)
        nodes = []
        for row in results:
            nid, node = row
            props = dict(node.items())
            props["_id"] = nid
            nodes.append(props)
        return nodes

    def _compute_score(
        self,
        left: dict,
        right: dict,
        signals: list[SignalConfig],
        total_weight: float,
    ) -> float:
        if total_weight == 0:
            return 0.0
        score = 0.0
        for signal in signals:
            fn = SIGNAL_REGISTRY.get(signal.type)
            if fn is None:
                logger.warning("Signal inconnu : '%s'", signal.type)
                continue
            score += fn(left.get(signal.left_field), right.get(signal.right_field)) * signal.weight
        return score / total_weight

    def _merge_rel(
        self, left_id: int, right_id: int, comp: ComputationConfig, score: float
    ) -> None:
        rel_props = {
            k: score if _PLACEHOLDER_RE.match(v) else v
            for k, v in comp.rel_properties.items()
        }
        query = (
            "MATCH (a) WHERE id(a) = $left_id "
            "MATCH (b) WHERE id(b) = $right_id "
            f"MERGE (a)-[r:{comp.rel}]->(b) "
            "SET r += $props"
        )
        db.cypher_query(query, {"left_id": left_id, "right_id": right_id, "props": rel_props})
        logger.debug(
            "Relation créée : id(%d) -[%s]-> id(%d) (score=%.3f)",
            left_id,
            comp.rel,
            right_id,
            score,
        )
