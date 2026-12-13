"""Run SQL against SECLENDING.DESK from the terminal (agent and owner use).

Uses the same connection settings as the Streamlit app: .streamlit/secrets.toml,
section [connections.snowflake], key-pair auth. Never prints secret values.

Examples (from the repo root):
    .venv/bin/python scripts/run_sql.py sql/01_views.sql        # run every statement in a file
    .venv/bin/python scripts/run_sql.py --checks C1-C8          # run checks from sql/99_checks.sql
    .venv/bin/python scripts/run_sql.py --checks C7,C8
    .venv/bin/python scripts/run_sql.py -q "SELECT COUNT(*) FROM V_DAILY_FEES"
"""
import argparse
import re
import sys
from pathlib import Path

import snowflake.connector
import toml

REPO = Path(__file__).resolve().parent.parent
SECRETS = REPO / ".streamlit" / "secrets.toml"
CHECKS = REPO / "sql" / "99_checks.sql"
MAX_ROWS = 25


PUBLIC_IDENTITY = {   # read-only demo identity from sql/03_public_viewer.sql (D-014)
    "user": "DESK_PUBLIC_APP",
    "role": "DESK_VIEWER",
    "warehouse": "DESK_PUBLIC_WH",
    "private_key_file": str(Path("~/.snowflake/desk_public_rsa_key.p8").expanduser()),
}


def connect(as_public=False):
    cfg = dict(toml.load(SECRETS)["connections"]["snowflake"])
    if as_public:
        cfg.update(PUBLIC_IDENTITY)
        cfg.pop("password", None)
    params = {k: cfg[k] for k in ("account", "user", "role", "warehouse", "database", "schema") if k in cfg}
    if "private_key_file" in cfg:
        params["authenticator"] = "SNOWFLAKE_JWT"
        params["private_key_file"] = cfg["private_key_file"]
    elif "password" in cfg:
        params["password"] = cfg["password"]
    return snowflake.connector.connect(**params)


def show(cur):
    """Print a cursor's result set as a small text table."""
    if cur.description is None:
        return
    cols = [d[0] for d in cur.description]
    rows = cur.fetchmany(MAX_ROWS + 1)
    print("    " + " | ".join(cols))
    for row in rows[:MAX_ROWS]:
        print("    " + " | ".join("NULL" if v is None else str(v) for v in row))
    if len(rows) > MAX_ROWS:
        print(f"    ... more than {MAX_ROWS} rows")
    if not rows:
        print("    (no rows)")


def run_file(conn, path):
    for cur in conn.execute_string(Path(path).read_text(), remove_comments=True):
        first = (cur.query or "").strip().splitlines()[0][:90]
        print(f"> {first}")
        show(cur)


def parse_check_ids(spec):
    ids = []
    for part in spec.split(","):
        part = part.strip().upper()
        if "-" in part:
            lo, hi = (int(p.strip().lstrip("C")) for p in part.split("-"))
            ids += [f"C{i}" for i in range(lo, hi + 1)]
        else:
            ids.append(part)
    return ids


def load_checks():
    """Split 99_checks.sql into {check_id: sql} on header comments like '-- C7  ...'."""
    text = CHECKS.read_text()
    parts = re.split(r"^-- (C\d+)\b.*$", text, flags=re.M)
    # parts = [preamble, id1, body1, id2, body2, ...]; cut each body at the next section banner
    return {cid: re.split(r"^-- =+", body, flags=re.M)[0].strip()
            for cid, body in zip(parts[1::2], parts[2::2])}


def run_checks(conn, spec):
    checks = load_checks()
    failed = 0
    for cid in parse_check_ids(spec):
        if cid not in checks:
            print(f"{cid}: not found in {CHECKS.name}")
            failed += 1
            continue
        cur = conn.cursor().execute(checks[cid])
        rows = cur.fetchall()
        if rows:
            failed += 1
            print(f"{cid}: FAIL ({len(rows)} rows)")
            cols = [d[0] for d in cur.description]
            for row in rows[:MAX_ROWS]:
                print("    " + ", ".join(f"{c}={v}" for c, v in zip(cols, row)))
        else:
            print(f"{cid}: PASS")
    return failed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="SQL file to run, statement by statement")
    ap.add_argument("--checks", help="check IDs from sql/99_checks.sql, e.g. C1-C8 or C7,C8")
    ap.add_argument("-q", "--query", help="a single ad hoc query")
    ap.add_argument("--as-public", action="store_true",
                    help="connect as the read-only public demo user (DESK_PUBLIC_APP)")
    args = ap.parse_args()
    if not (args.file or args.checks or args.query):
        ap.error("give a file, --checks or -q")

    conn = connect(as_public=args.as_public)
    try:
        try:
            conn.cursor().execute("USE SCHEMA SECLENDING.DESK")
        except snowflake.connector.errors.ProgrammingError:
            pass  # schema doesn't exist yet (e.g. before 00_setup.sql has run)
        if args.file:
            run_file(conn, args.file)
        if args.query:
            cur = conn.cursor().execute(args.query)
            show(cur)
        failed = run_checks(conn, args.checks) if args.checks else 0
    finally:
        conn.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
