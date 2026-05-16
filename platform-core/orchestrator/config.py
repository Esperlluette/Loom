from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from collector import AbstractAdapter, load_adapter


@dataclass(frozen=True)
class SourceConfig:
    """Configuration résolue d'une source, produite par build_registry()."""

    adapter: AbstractAdapter
    processor_type: str
    mapping_path: Path
    package_path: Path


@dataclass(frozen=True)
class MotorConfig:
    """Configuration globale issue de motor.yaml."""

    neo4j_url: str
    registry: dict[str, SourceConfig]


def build_registry(motor_path: str | Path) -> MotorConfig:
    """Lit motor.yaml et construit le registre source_id → SourceConfig.

    Pour chaque package déclaré, scanne sources/*.yaml et instancie
    l'adaptateur correspondant via load_adapter().
    """
    motor_path = Path(motor_path)
    with open(motor_path) as f:
        motor = yaml.safe_load(f)

    registry: dict[str, SourceConfig] = {}

    for package_str in motor.get("packages", []):
        package_path = Path(package_str)
        for source_yaml in sorted((package_path / "sources").glob("*.yaml")):
            with open(source_yaml) as f:
                source = yaml.safe_load(f)

            source_id = source["id"]
            registry[source_id] = SourceConfig(
                adapter=load_adapter(source),
                processor_type=source["processor"],
                mapping_path=package_path / source["mapping"],
                package_path=package_path,
            )

    return MotorConfig(
        neo4j_url=motor["neo4j"],
        registry=registry,
    )