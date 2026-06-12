from neomodel import config as _neomodel_config

from .engine import OntologyEngine


def configure_neo4j(url: str) -> None:
    _neomodel_config.DATABASE_URL = url


__all__ = ["OntologyEngine", "configure_neo4j"]
