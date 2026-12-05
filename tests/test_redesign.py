"""Unit tests for redesigned modules (Deliverable 11)."""
from __future__ import annotations

import unittest
from unittest.mock import MagicMock

import pandas as pd

from config.universe import VENUES, get_venue
from data.normalize import normalize_ticker, split_suffix


class TestUniverse(unittest.TestCase):
    def test_venue_count(self):
        self.assertEqual(len(VENUES), 48)

    def test_get_venue(self):
        v = get_venue(3)  # NSE
        self.assertEqual(v.name, "NSE India")
        self.assertEqual(v.country, "IN")


class TestNormalization(unittest.TestCase):
    def test_split_suffix(self):
        self.assertEqual(split_suffix("RELIANCE.NS"), ("RELIANCE", ".NS"))
        self.assertEqual(split_suffix("AAPL"), ("AAPL", ""))

    def test_normalize_ticker(self):
        self.assertEqual(normalize_ticker("  aapl  "), "AAPL")


if __name__ == "__main__":
    unittest.main()
