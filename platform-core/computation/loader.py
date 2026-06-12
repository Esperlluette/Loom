from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class SignalConfig:
    type: str
    left_field: str
    right_field: str
    weight: float


@dataclass
class ComputationConfig:
    id: str
    left: str
    right: str
    signals: list[SignalConfig]
    threshold: float
    rel: str
    rel_properties: dict[str, str]
    runs_after: list[str]


def load_computation(yaml_path: Path) -> ComputationConfig:
    with open(yaml_path) as f:
        data = yaml.safe_load(f)

    signals = [
        SignalConfig(
            type=s["type"],
            left_field=s["left_field"],
            right_field=s["right_field"],
            weight=float(s["weight"]),
        )
        for s in data["match"]["signals"]
    ]

    return ComputationConfig(
        id=data["id"],
        runs_after=list(data.get("runs_after") or []),
        left=data["match"]["left"],
        right=data["match"]["right"],
        signals=signals,
        threshold=float(data["match"]["threshold"]),
        rel=data["creates"]["rel"],
        rel_properties={k: str(v) for k, v in data["creates"].get("properties", {}).items()},
    )


def load_computations(computations_path: Path) -> list[ComputationConfig]:
    if not computations_path.exists():
        return []
    return [
        load_computation(yaml_file)
        for yaml_file in sorted(computations_path.glob("*.yaml"))
    ]
