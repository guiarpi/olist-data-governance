"""
validate_contracts.py
---------------------
Checks every data contract in governance/data_contracts/ against the marts as
actually built in DuckDB. A contract is only worth something if it's enforced:
this script runs in CI and exits non-zero on any violation.

Checks per table:
  - the table exists
  - columns: none missing, none undeclared, same order not required
  - types: exact match with the materialized DuckDB type
  - nullable: false  -> no NULLs
  - unique: true     -> no duplicates
  - accepted_values  -> every non-NULL value is in the list
  - min / max        -> every non-NULL value within bounds

Usage:
    python governance/tools/validate_contracts.py [--db PATH] [--contracts DIR]

Env: OLIST_DB_PATH (default: sibling checkout ../olist-data-platform/data/olist.duckdb)
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import duckdb
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = REPO_ROOT.parent / "olist-data-platform" / "data" / "olist.duckdb"
DEFAULT_CONTRACTS = REPO_ROOT / "governance" / "data_contracts"
SCHEMA = "main_marts"


@dataclass
class Violation:
    table: str
    column: str | None
    check: str
    detail: str

    def __str__(self) -> str:
        where = f"{self.table}.{self.column}" if self.column else self.table
        return f"FAIL  {where:55s} {self.check:16s} {self.detail}"


def load_contracts(contracts_dir: Path) -> list[dict]:
    contracts = []
    for path in sorted(contracts_dir.glob("*.yml")):
        doc = yaml.safe_load(path.read_text())
        doc["_path"] = path
        contracts.append(doc)
    if not contracts:
        raise SystemExit(f"No contracts found in {contracts_dir}")
    return contracts


def sql_literal(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def validate_contract(con: duckdb.DuckDBPyConnection, contract: dict, schema: str = SCHEMA) -> list[Violation]:
    table = contract["contract"]["name"]
    fq = f'{schema}."{table}"'
    out: list[Violation] = []

    actual = dict(
        con.execute(
            "select column_name, data_type from information_schema.columns "
            "where table_schema = ? and table_name = ? order by ordinal_position",
            [schema, table],
        ).fetchall()
    )
    if not actual:
        return [Violation(table, None, "exists", f"table {fq} not found")]

    declared = {c["column"]: c for c in contract["schema"]}
    for name in declared.keys() - actual.keys():
        out.append(Violation(table, name, "column_missing", "declared in contract, absent from table"))
    for name in actual.keys() - declared.keys():
        out.append(Violation(table, name, "column_undeclared", "present in table, not in contract"))

    for name, spec in declared.items():
        if name not in actual:
            continue
        col = f'"{name}"'
        if actual[name] != spec["type"]:
            out.append(Violation(table, name, "type", f"contract {spec['type']}, table {actual[name]}"))
        if spec.get("nullable") is False:
            n = con.execute(f"select count(*) from {fq} where {col} is null").fetchone()[0]
            if n:
                out.append(Violation(table, name, "not_null", f"{n:,} NULL rows"))
        if spec.get("unique"):
            n = con.execute(
                f"select count(*) from (select {col} from {fq} where {col} is not null group by 1 having count(*) > 1)"
            ).fetchone()[0]
            if n:
                out.append(Violation(table, name, "unique", f"{n:,} duplicated values"))
        if "accepted_values" in spec:
            allowed = ", ".join(sql_literal(v) for v in spec["accepted_values"])
            bad = con.execute(
                f"select {col}, count(*) from {fq} where {col} is not null and {col} not in ({allowed}) "
                "group by 1 order by 2 desc limit 5"
            ).fetchall()
            if bad:
                out.append(Violation(table, name, "accepted_values", f"unexpected: {bad}"))
        for bound, op in (("min", "<"), ("max", ">")):
            if bound in spec:
                n = con.execute(f"select count(*) from {fq} where {col} {op} {sql_literal(spec[bound])}").fetchone()[0]
                if n:
                    out.append(Violation(table, name, bound, f"{n:,} rows {op} {spec[bound]}"))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--db", default=os.environ.get("OLIST_DB_PATH", str(DEFAULT_DB)))
    parser.add_argument("--contracts", default=str(DEFAULT_CONTRACTS))
    args = parser.parse_args(argv)

    con = duckdb.connect(args.db, read_only=True)
    violations: list[Violation] = []
    for contract in load_contracts(Path(args.contracts)):
        found = validate_contract(con, contract)
        name, version = contract["contract"]["name"], contract["contract"]["version"]
        status = "OK  " if not found else "FAIL"
        print(f"{status}  {name} v{version}: {len(contract['schema'])} columns, {len(found)} violation(s)")
        violations.extend(found)
    con.close()

    for v in violations:
        print(v)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
