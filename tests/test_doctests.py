"""Run the package docstring examples as tests."""

from __future__ import annotations

import doctest
import unittest

import statutory_interest
import statutory_interest.engine


def load_tests(loader, tests, pattern):
    tests.addTests(doctest.DocTestSuite(statutory_interest))
    tests.addTests(doctest.DocTestSuite(statutory_interest.engine))
    return tests


if __name__ == "__main__":
    unittest.main()
