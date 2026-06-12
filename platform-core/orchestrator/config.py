from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from collector import AbstractAdapter, load_adapter
from computation.loader import ComputationConfig, load_computations


@dataclass(frozen=True)
class SourceConfig:
    """Configuration résolue d'une source, produite par build_registry()."""

    adapter: AbstractAdapter
    processor_type: str
    mapping_path: Path
    package_path: Path


@dataclass
class MotorConfig:
    """Configuration globale issue de motor.yaml."""

    neo4j_url: str
    registry: dict[str, SourceConfig]
    computations: list[ComputationConfig]


def build_registry(motor_path: str | Path) -> MotorConfig:
    """Lit motor.yaml et construit le registre source_id → SourceConfig.

    Pour chaque package déclaré, scanne sources/*.yaml et instancie
    l'adaptateur correspondant via load_adapter(). Charge aussi les
    computations/*.yaml de chaque package.
    """
    motor_path = Path(motor_path)
    with open(motor_path) as f:
        motor = yaml.safe_load(f)

    # Chemins de packages résolus relativement au répertoire de motor.yaml
    # (racine projet), pas au cwd — l'orchestrateur tourne quel que soit le dossier.
    root = motor_path.parent
    registry: dict[str, SourceConfig] = {}
    all_computations: list[ComputationConfig] = []

    for package_str in motor.get("packages", []):
        package_path = root / package_str
        for source_yaml in sorted((package_path / "sources").glob("*.yaml")):
            with open(source_yaml) as f:
                source = yaml.safe_load(f)

            source_id = source["id"]
            source["_package_path"] = str(package_path.resolve())
            registry[source_id] = SourceConfig(
                adapter=load_adapter(source),
                processor_type=source["processor"],
                mapping_path=package_path / source["mapping"],
                package_path=package_path,
            )

        all_computations.extend(load_computations(package_path / "computations"))

    return MotorConfig(
        neo4j_url=motor["neo4j"],
        registry=registry,
        computations=all_computations,
    )