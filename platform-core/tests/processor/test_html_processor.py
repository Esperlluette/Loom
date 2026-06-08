from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from processor.mapped_record import MappedRecord
from processor.processors.html_processor import HtmlProcessor

_FIXTURE = Path(__file__).parent / "fixtures" / "pole_emploi_offres.html"


def _make_doc(data, source="pole_emploi", doc_type="offer.collected") -> MagicMock:
    """Minimal RawDocument stand-in — the processor only reads .id, .time, .data."""
    doc = MagicMock()
    doc.id = "test-uuid-0001"
    doc.time = datetime(2026, 6, 8, 12, 0, 0, tzinfo=timezone.utc)
    doc.data = data
    doc.source = source
    doc.type = doc_type
    return doc


# Mapping façon "cartographie de marché" : 1 record Company par offre, dont la
# ville (scalaire → 1 nœud Location) et les technos (liste → N nœuds Technology).
_POLE_EMPLOI_MAPPING = {
    "target_type": "Company",
    "iterate": "li.result-card",
    "maps": [
        {"from": "span.company", "to": "company"},
        {"from": "span.location", "to": "city"},
        {"from": "a.offer-link", "attr": "href", "to": "last_offer_url"},
        {"from": "ul.skills li.skill", "to": "technologies", "all": True},
    ],
}


@pytest.fixture
def html() -> str:
    return _FIXTURE.read_text(encoding="utf-8")


class TestPoleEmploiCartography:
    def setup_method(self):
        self.processor = HtmlProcessor()

    def test_one_record_per_offer_card(self, html):
        records = self.processor.process(_make_doc(html), _POLE_EMPLOI_MAPPING)
        assert len(records) == 3
        assert all(r.target_type == "Company" for r in records)

    def test_text_and_attribute_extraction(self, html):
        records = self.processor.process(_make_doc(html), _POLE_EMPLOI_MAPPING)
        first = records[0]
        assert first.fields["company"] == "ACME Corp"
        assert first.fields["city"] == "Paris (75)"
        assert first.fields["last_offer_url"].endswith("/ABC123")

    def test_multivalue_skills_become_a_list(self, html):
        records = self.processor.process(_make_doc(html), _POLE_EMPLOI_MAPPING)
        assert records[0].fields["technologies"] == ["Python", "Docker", "AWS"]

    def test_single_skill_is_still_a_list_not_a_string(self, html):
        # Contrat critique : match_list itérerait sur les caractères d'une str.
        records = self.processor.process(_make_doc(html), _POLE_EMPLOI_MAPPING)
        globex = records[1]
        assert globex.fields["company"] == "Globex"
        assert globex.fields["technologies"] == ["Python"]
        assert isinstance(globex.fields["technologies"], list)

    def test_no_skills_yields_empty_list_not_missing(self, html):
        records = self.processor.process(_make_doc(html), _POLE_EMPLOI_MAPPING)
        initech = records[2]
        assert initech.fields["company"] == "Initech"
        assert initech.fields["city"] == "Télétravail"
        assert initech.fields["technologies"] == []

    def test_envelope_fields_match_doc(self, html):
        records = self.processor.process(_make_doc(html), _POLE_EMPLOI_MAPPING)
        for r in records:
            assert r.source_id == "test-uuid-0001"
            assert isinstance(r.collected_at, str)
            assert r.collected_at == datetime(2026, 6, 8, 12, 0, 0, tzinfo=timezone.utc).isoformat()


class TestHtmlProcessorSingleObject:
    def setup_method(self):
        self.processor = HtmlProcessor()

    def test_no_iterate_treats_document_as_one_item(self):
        doc = _make_doc("<html><h1 class='t'>Hello</h1></html>")
        mapping = {"target_type": "Page", "maps": [{"from": "h1.t", "to": "title"}]}
        records = self.processor.process(doc, mapping)
        assert len(records) == 1
        assert records[0].fields == {"title": "Hello"}

    def test_missing_selector_is_omitted(self):
        doc = _make_doc("<div><span class='a'>x</span></div>")
        mapping = {
            "target_type": "T",
            "maps": [
                {"from": "span.a", "to": "a"},
                {"from": "span.missing", "to": "b"},
            ],
        }
        records = self.processor.process(doc, mapping)
        assert records[0].fields == {"a": "x"}


class TestHtmlProcessorRobustness:
    """Never raise on input data — a bad document must not wedge queue.join()."""

    def setup_method(self):
        self.processor = HtmlProcessor()

    @pytest.mark.parametrize("bad", [None, 42, {"not": "html"}, ["list"]])
    def test_non_string_payload_returns_empty(self, bad):
        records = self.processor.process(_make_doc(bad), _POLE_EMPLOI_MAPPING)
        assert records == []

    def test_empty_string_yields_no_cards(self):
        records = self.processor.process(_make_doc(""), _POLE_EMPLOI_MAPPING)
        assert records == []

    def test_malformed_html_does_not_crash(self):
        doc = _make_doc("<ul class=result-list><li class='result-card'><span class='company'>X")
        records = self.processor.process(doc, _POLE_EMPLOI_MAPPING)
        assert len(records) == 1
        assert records[0].fields["company"] == "X"
        assert records[0].fields["technologies"] == []


class TestHtmlProcessorRegistry:
    def test_registered_under_html_key(self):
        from processor.registry import _REGISTRY
        assert _REGISTRY.get("html") is HtmlProcessor

    def test_load_processor_returns_html_instance(self):
        from processor.registry import load_processor
        assert isinstance(load_processor("html"), HtmlProcessor)
