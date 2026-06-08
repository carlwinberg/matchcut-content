#!/usr/bin/env python3
"""Regression suite for the content gate (MCG-17).

Proves the validator actually rejects what it should: a golden valid pack passes
cleanly, and each adversarial fixture fails on *exactly* its intended rule (asserted
by the failing schema keyword + JSON path, or by the lint message) — and nothing
else. Guards MCG-12..MCG-15 against regressions.

Run:  python tests/test_fixtures.py     (also discoverable via `python -m unittest`)
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # make `tools` importable however this is invoked

from tools.validate import load_pack, load_validator, lint_pack, schema_errors  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"

# Packs that must pass both passes cleanly.
VALID = [
    ROOT / "packs" / "noir_shadows_2026-w23.yaml",   # golden: the design page's worked example
    FIX / "valid" / "minimal_no_entity.yaml",         # entity is optional (MCG-13)
]

# Each invalid fixture must fail on exactly one rule.
#   schema rule -> (validator keyword, json_path) ; lint must be clean
#   lint rule   -> ("lint", marker substring)     ; schema must be clean
INVALID = {
    "missing_explanation":  ("required", "$.questions[0]"),
    "missing_pack_version": ("required", "$"),
    "zero_correct":         ("contains", "$.questions[0].options"),
    "two_correct":          ("maxContains", "$.questions[0].options"),
    "unknown_type":         ("enum", "$.questions[0].type"),
    "extra_property":       ("additionalProperties", "$.questions[0]"),
    "filename_id_mismatch": ("lint", "filename stem"),
    "closes_before_opens":  ("lint", "must be on or before"),
}


class GoldenValid(unittest.TestCase):
    def test_valid_packs_pass_cleanly(self):
        v = load_validator()
        for path in VALID:
            with self.subTest(pack=path.name):
                data = load_pack(path)
                self.assertEqual(schema_errors(v, data), [], f"{path.name}: unexpected schema errors")
                self.assertEqual(lint_pack(path, data), [], f"{path.name}: unexpected lint errors")


class AdversarialInvalid(unittest.TestCase):
    def test_each_fixture_fails_on_its_rule(self):
        v = load_validator()
        for stem, (kind, marker) in INVALID.items():
            path = FIX / "invalid" / f"{stem}.yaml"
            with self.subTest(fixture=path.name):
                self.assertTrue(path.exists(), f"missing fixture {path}")
                data = load_pack(path)
                schema_kw = {(e.validator, e.json_path) for e in v.iter_errors(data)}
                lint = lint_pack(path, data)
                if kind == "lint":
                    self.assertEqual(schema_kw, set(), f"{stem}: expected schema-clean, got {schema_kw}")
                    self.assertTrue(any(marker in m for m in lint),
                                    f"{stem}: no lint message containing {marker!r}; got {lint}")
                else:
                    self.assertIn((kind, marker), schema_kw,
                                  f"{stem}: expected schema {(kind, marker)} among {schema_kw}")
                    self.assertEqual(lint, [], f"{stem}: expected lint-clean, got {lint}")

    def test_every_invalid_fixture_is_mapped(self):
        """No broken fixture may sit unasserted (or vice versa)."""
        present = {p.stem for p in (FIX / "invalid").glob("*.yaml")}
        self.assertEqual(present, set(INVALID),
                         "every invalid fixture must have an expectation and vice versa")


if __name__ == "__main__":
    unittest.main(verbosity=2)
