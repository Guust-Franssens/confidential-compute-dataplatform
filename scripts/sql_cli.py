"""
purpose: tiny SQL CLI for the confidential cluster's SQL endpoint (Simba Spark ODBC).
usage:   python scripts/sql_cli.py -q "SELECT ..."   # one-shot query
         python scripts/sql_cli.py                    # interactive prompt (type SQL, 'exit' to quit)

Auth is a short-lived PAT minted via the ambient Databricks CLI auth and deleted on exit.
"""

from __future__ import annotations

import argparse
import logging

import pyodbc

from dbx_common import (
    bearer_token,
    get_client,
    odbc_connection_string_oauth,
    resolve_cluster_endpoint_or_exit,
)

_LOGGER = logging.getLogger(__name__)

DEFAULT_CLUSTER = "confidential-compute-demo"


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-q", "--query", help="SQL to run; omit for an interactive prompt")
    p.add_argument("--cluster-name", default=DEFAULT_CLUSTER, help="Confidential cluster name")
    return p.parse_args()


def run_query(cur: pyodbc.Cursor, sql: str) -> None:
    """Execute one statement and pretty-print any result set."""
    cur.execute(sql)
    if cur.description is None:
        print("(ok)")
        return
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    print(" | ".join(cols))
    print("-+-".join("-" * len(c) for c in cols))
    for r in rows:
        print(" | ".join("" if v is None else str(v) for v in r))
    print(f"({len(rows)} rows)")


def repl(cur: pyodbc.Cursor, http_path: str) -> None:
    """Run a simple read-eval-print loop against the endpoint."""
    print(f"Connected to {http_path}. Type SQL, or 'exit'.")
    while True:
        try:
            sql = input("sql> ").strip()
        except EOFError:
            break
        if sql == "":
            continue
        if sql.lower() in {"exit", "quit"}:
            break
        try:
            run_query(cur, sql)
        except pyodbc.Error as ex:
            print(f"ERROR: {ex}")


def main() -> None:
    """Connect to the confidential cluster endpoint and run a query or a prompt."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = parse_args()
    _LOGGER.info("Authenticating to Databricks (Entra)...")
    w = get_client()
    _LOGGER.info("Resolving cluster '%s'...", args.cluster_name)
    ep = resolve_cluster_endpoint_or_exit(w, args.cluster_name)
    _LOGGER.info("Connecting to %s (confidential compute)...", ep.http_path)
    with pyodbc.connect(odbc_connection_string_oauth(ep, bearer_token(w)), autocommit=True) as conn:
        cur = conn.cursor()
        if args.query:
            _LOGGER.info("Running query...")
            run_query(cur, args.query)
        else:
            repl(cur, ep.http_path)


if __name__ == "__main__":
    main()
