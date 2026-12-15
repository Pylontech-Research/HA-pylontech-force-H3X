"""Tests for the repository metadata validator."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

SCRIPTS_PATH = Path(__file__).parents[1] / "scripts"


def _load_validator():
    spec = importlib.util.spec_from_file_location(
        "fh3x_validate_repository", SCRIPTS_PATH / "validate_repository.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


VALIDATOR = _load_validator()
MISSING_LIST_ERROR = "manifest.json requirements must be a non-empty list"
EMPTY_ENTRY_ERROR = "manifest.json requirements must be non-empty strings"


class TestDependencyPinErrors(unittest.TestCase):
    """Verify the manifest requirement check rejects exact pins."""

    def test_accepts_a_minimum_version(self) -> None:
        self.assertEqual(VALIDATOR._dependency_pin_errors(["pymodbus>=3.13.1"]), [])

    def test_rejects_an_exact_pin(self) -> None:
        errors = VALIDATOR._dependency_pin_errors(["pymodbus==3.13.1"])

        self.assertEqual(len(errors), 1)
        self.assertIn("minimum version", errors[0])

    def test_rejects_a_missing_requirement_list(self) -> None:
        for requirements in (None, []):
            with self.subTest(requirements=requirements):
                self.assertEqual(
                    VALIDATOR._dependency_pin_errors(requirements),
                    [MISSING_LIST_ERROR],
                )

    def test_rejects_an_empty_requirement(self) -> None:
        self.assertEqual(
            VALIDATOR._dependency_pin_errors(["  "]),
            [EMPTY_ENTRY_ERROR],
        )


if __name__ == "__main__":
    unittest.main()
