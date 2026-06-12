from processor.mapped_record import MappedRecord
from processor.base import AbstractProcessor
from processor.registry import register, load_processor
from processor.mapping import load_mapping
import processor.processors  # noqa: F401

from processor.processors.json_processor import JsonProcessor
from processor.processors.html_processor import HtmlProcessor

__all__ = [
    "MappedRecord",
    "AbstractProcessor",
    "JsonProcessor",
    "HtmlProcessor",
    "register",
    "load_processor",
    "load_mapping",
]