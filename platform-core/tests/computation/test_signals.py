from __future__ import annotations

import pytest

from computation.signals import exact, keyword_overlap


class TestExact:
    def test_identical_strings(self):
        assert exact("alice", "alice") == 1.0

    def test_case_insensitive(self):
        assert exact("Alice", "alice") == 1.0

    def test_strips_whitespace(self):
        assert exact("  alice  ", "alice") == 1.0

    def test_different_strings(self):
        assert exact("alice", "bob") == 0.0

    def test_left_none(self):
        assert exact(None, "alice") == 0.0

    def test_right_none(self):
        assert exact("alice", None) == 0.0

    def test_both_none(self):
        assert exact(None, None) == 0.0

    def test_numeric_values(self):
        assert exact(42, 42) == 1.0
        assert exact(42, 43) == 0.0


class TestKeywordOverlap:
    def test_identical(self):
        assert keyword_overlap("show hn rust compiler", "show hn rust compiler") == 1.0

    def test_partial_overlap(self):
        # {"show","hn","rust","compiler","rocks"} ∩ {"show","hn","rust","compiler","fast"}
        # intersection=4, union=6
        result = keyword_overlap("show hn rust compiler rocks", "show hn rust compiler fast")
        assert pytest.approx(result, abs=1e-9) == 4 / 6

    def test_no_overlap(self):
        assert keyword_overlap("database trends", "career advice") == 0.0

    def test_left_empty(self):
        assert keyword_overlap("", "hello") == 0.0

    def test_right_none(self):
        assert keyword_overlap("hello", None) == 0.0

    def test_both_none(self):
        assert keyword_overlap(None, None) == 0.0

    def test_case_insensitive(self):
        assert keyword_overlap("Rust Compiler", "rust compiler") == 1.0

    def test_single_shared_word(self):
        # {"python"} ∩ {"python","rocks"} = 1, union = 2
        result = keyword_overlap("python", "python rocks")
        assert pytest.approx(result, abs=1e-9) == 0.5
