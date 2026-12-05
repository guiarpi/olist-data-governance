"""
generate_dictionary.py
----------------------
Renders governance/data_dictionary.md from the data contracts, so the
dictionary can never drift from what's actually enforced.

Usage:
    python governance/tools/generate_dictionary.py           # write the file
    python governance/tools/generate_dictionary.py --check   # exit 1 if the file is stale (CI)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = REPO_ROOT / "governance" / "data_contracts"
OUTPUT = REPO_ROOT / "governance" / "data_dictionary.md"

# Display order: the fact table first, then seller and customer views.
ORDER = ["mart_orders", "mart_seller_performance", "mart_customer_segments"]

HEADER = """# Data Dictionary: olist-data-platform marts

<!-- GENERATED FILE: edit governance/data_contracts/*.yml, then run
     python governance/tools/generate_dictionary.py -->

Every column in the three marts produced by
[`olist-data-platform`](https://github.com/guiarpi/olist-data-platform). This file is
generated from the data contracts, and both are checked against the built tables in CI,
so types and rules shown here are what the data actually guarantees. Staging and
intermediate models are internal to the pipeline (see that repo's dbt docs).

**Nullable**: `no` means enforced not-null. **Rules**: enforced constraints.
**PII** (see [`privacy/privacy_annotations.md`](privacy/privacy_annotations.md)):
`none`, `indirect` (quasi-identifier, re-identifying only in combination),
`pseudonymous` (stable non-human-readable ID). No direct identifiers exist in the marts.
"""


def rules(col: dict) -> str:
    out = []
    if col.get("unique"):
        out.append("unique")
    if "accepted_values" in col:
        out.append("in {" + ", ".join(str(v) for v in col["accepted_values"]) + "}")
    if "min" in col:
        out.append(f">= {col['min']}")
    if "max" in col:
        out.append(f"<= {col['max']}")
    return "; ".join(out)


def cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def render() -> str:
    contracts = {}
    for path in CONTRACTS_DIR.glob("*.yml"):
        doc = yaml.safe_load(path.read_text())
        contracts[doc["contract"]["name"]] = doc
    names = [n for n in ORDER if n in contracts] + sorted(set(contracts) - set(ORDER))

    parts = [HEADER]
    for name in names:
        c = contracts[name]
        meta = c["contract"]
        parts.append(f"\n## {name}\n")
        parts.append(
            f"{cell(c['description'])}\n\n"
            f"Grain: `{c['grain']}` · Owner: **{meta['owner']['team']}** · "
            f"Contract: [`v{meta['version']}`](data_contracts/{name}.yml)"
        )
        parts.append("\n| Column | Type | Nullable | Rules | Description | PII |\n|---|---|---|---|---|---|")
        for col in c["schema"]:
            pii = col.get("pii", "none")
            if col.get("pii_note"):
                pii += f" ({cell(col['pii_note'])})"
            parts.append(
                f"| `{col['column']}` | {col['type']} | {'yes' if col.get('nullable', True) else 'no'} | "
                f"{cell(rules(col))} | {cell(col.get('description', ''))} | {pii} |"
            )
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if data_dictionary.md is out of date")
    args = parser.parse_args(argv)

    content = render()
    if args.check:
        current = OUTPUT.read_text() if OUTPUT.exists() else ""
        if current != content:
            print(f"{OUTPUT.relative_to(REPO_ROOT)} is stale: run governance/tools/generate_dictionary.py")
            return 1
        print("data_dictionary.md is up to date with the contracts")
        return 0
    OUTPUT.write_text(content)
    print(f"Wrote {OUTPUT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
