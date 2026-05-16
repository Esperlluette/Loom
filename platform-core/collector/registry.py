from __future__ import annotations

from typing import Any

from .base import AbstractAdapter

_REGISTRY: dict[str, type[AbstractAdapter]] = {}


def register(adapter_type: str):
    """Décore une classe AbstractAdapter et l'enregistre dans le registre global.

    Usage :
        @register("http")
        class HttpAdapter(AbstractAdapter):
            ...
    """
    def decorator(cls: type[AbstractAdapter]) -> type[AbstractAdapter]:
        _REGISTRY[adapter_type] = cls
        return cls

    return decorator


def load_adapter(config: dict[str, Any]) -> AbstractAdapter:
    """Instancie un adaptateur depuis un dict de configuration YAML.

    Résout la classe via le champ 'type'. Lève ValueError si le type
    est absent ou inconnu.
    """
    adapter_type = config.get("type")
    if adapter_type is None:
        raise ValueError("Le champ 'type' est absent de la configuration source.")

    cls = _REGISTRY.get(adapter_type)
    if cls is None:
        raise ValueError(
            f"Adaptateur inconnu : '{adapter_type}'. "
            f"Types enregistrés : {sorted(_REGISTRY)}"
        )

    return cls(config)