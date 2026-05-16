from __future__ import annotations

from typing import Callable, Type

from processor.base import AbstractProcessor

_REGISTRY: dict[str, Type[AbstractProcessor]] = {}


def register(name: str) -> Callable[[Type[AbstractProcessor]], Type[AbstractProcessor]]:
    """Class decorator that registers a processor under a given name.

    Usage::

        @register("json")
        class JsonProcessor(AbstractProcessor):
            ...

    Args:
        name: Identifier used to retrieve this processor via load_processor().

    Raises:
        ValueError: If a processor is already registered under that name.
    """

    def decorator(cls: Type[AbstractProcessor]) -> Type[AbstractProcessor]:
        if name in _REGISTRY:
            raise ValueError(f"Processor '{name}' is already registered.")
        _REGISTRY[name] = cls
        return cls

    return decorator


def load_processor(name: str) -> AbstractProcessor:
    """Instantiate and return a registered processor by name.

    Args:
        name: The name passed to @register.

    Returns:
        A fresh instance of the corresponding processor.

    Raises:
        KeyError: If no processor is registered under that name.
    """
    if name not in _REGISTRY:
        raise KeyError(
            f"No processor registered for '{name}'. "
            f"Available: {sorted(_REGISTRY)}"
        )
    return _REGISTRY[name]()