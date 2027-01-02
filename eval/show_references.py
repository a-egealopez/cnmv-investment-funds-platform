"""Run the reference SQL of each question and show its result."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from api import queries
from assistant.guardrails import validate
from config import EXPORTS_DIR

if __name__ == "__main__":
    con = queries.connect(EXPORTS_DIR / "gold_bi")
    for item in yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")):
        print(f"\n{item['id']}: {item['question']}")
        if "sql" in item:
            con.sql(validate(item["sql"])).show()
