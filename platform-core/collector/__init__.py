# collector/__init__.py
from .base import AbstractAdapter
from .raw_document import RawDocument
from .registry import load_adapter

from . import adapters  # noqa: F401 — doit rester en dernier

__all__ = ["AbstractAdapter", "RawDocument", "load_adapter"]