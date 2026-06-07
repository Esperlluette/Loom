from processor.mapped_record import MappedRecord
from processor.base import AbstractProcessor
from processor.registry import register, load_processor
from processor.mapping import load_mapping
import processor.processors  # noqa: F401

from processor.processors.json_processor import JsonProcessor

__all__ = [
    "MappedRecord",
    "AbstractProcessor",
    "JsonProcessor",
    "register",
    "load_processor",
    "load_mapping",
]