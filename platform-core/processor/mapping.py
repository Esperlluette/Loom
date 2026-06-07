from __future__ import annotations

from pathlib import Path

import yaml


def load_mapping(path: Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)
