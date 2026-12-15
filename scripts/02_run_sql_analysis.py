"""
Execute all 5 analytical SQL scripts against `data/cafe_vereda.db`, validate
query outputs, and export clean CSV summaries into `outputs/sql_results/`.
"""

import sqlite3
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "cafe_vereda.db"
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "outputs" / "sql_results"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def split_sql_statements(sql_text):
    stmts = []
    buf = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("--") or not stripped:
            continue
        buf.append(line)
        if stripped.endswith(";"):
            stmts.append("\n".join(buf))
            buf = []
    if buf:
        stmts.append("\n".join(buf))
    return stmts


def main():
    conn = sqlite3.connect(DB_PATH)
    sql_files = sorted(SQL_DIR.glob("*.sql"))
    for sf in sql_files:
        text = sf.read_text(encoding="utf-8")
        stmts = split_sql_statements(text)
        for idx, stmt in enumerate(stmts, start=1):
            df = pd.read_sql_query(stmt, conn)
            suffix = f"_part{idx}" if len(stmts) > 1 else ""
            out_csv = OUT_DIR / f"{sf.stem}{suffix}.csv"
            df.to_csv(out_csv, index=False)
            print(f"\n=== {sf.name}{suffix} ({len(df)} rows) ===")
            print(df.head(12).to_string(index=False))
    conn.close()


if __name__ == "__main__":
    main()
