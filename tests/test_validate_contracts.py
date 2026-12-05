"""Negative tests: the validator must catch each kind of contract violation.

Run: python -m unittest discover -s tests
"""

import sys
import unittest
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "governance" / "tools"))
from validate_contracts import validate_contract  # noqa: E402

CONTRACT = {
    "contract": {"name": "t", "version": "1.0.0"},
    "schema": [
        {"column": "id", "type": "VARCHAR", "nullable": False, "unique": True},
        {"column": "tier", "type": "VARCHAR", "nullable": False, "accepted_values": ["a", "b"]},
        {"column": "amount", "type": "DECIMAL(38,2)", "nullable": True, "min": 0},
        {"column": "score", "type": "BIGINT", "nullable": True, "accepted_values": [1, 2, 3]},
    ],
}
GOOD_ROWS = "('x', 'a', 1.50, 1), ('y', 'b', 0, NULL)"


def make_db(create: str = "id VARCHAR, tier VARCHAR, amount DECIMAL(38,2), score BIGINT", rows: str = GOOD_ROWS):
    con = duckdb.connect()
    con.execute("create schema main_marts")
    con.execute(f"create table main_marts.t ({create})")
    if rows:
        con.execute(f"insert into main_marts.t values {rows}")
    return con


def checks(con):
    return sorted(v.check for v in validate_contract(con, CONTRACT))


class ValidateContractTests(unittest.TestCase):
    def test_clean_table_passes(self):
        self.assertEqual(checks(make_db()), [])

    def test_missing_table(self):
        con = duckdb.connect()
        con.execute("create schema main_marts")
        self.assertEqual(checks(con), ["exists"])

    def test_missing_and_undeclared_columns(self):
        con = make_db("id VARCHAR, tier VARCHAR, amount DECIMAL(38,2), extra INTEGER", "('x', 'a', 1, 7)")
        self.assertEqual(checks(con), ["column_missing", "column_undeclared"])

    def test_type_drift(self):
        con = make_db("id VARCHAR, tier VARCHAR, amount DOUBLE, score BIGINT")
        self.assertEqual(checks(con), ["type"])

    def test_null_in_not_nullable(self):
        self.assertEqual(checks(make_db(rows=GOOD_ROWS + ", ('z', NULL, 1, 1)")), ["not_null"])

    def test_duplicate_key(self):
        self.assertEqual(checks(make_db(rows=GOOD_ROWS + ", ('x', 'a', 1, 1)")), ["unique"])

    def test_unexpected_value(self):
        self.assertEqual(checks(make_db(rows=GOOD_ROWS + ", ('z', 'c', 1, 9)")), ["accepted_values", "accepted_values"])

    def test_below_min(self):
        self.assertEqual(checks(make_db(rows=GOOD_ROWS + ", ('z', 'a', -5, 1)")), ["min"])


if __name__ == "__main__":
    unittest.main()
