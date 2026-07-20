"""
purpose: print the confidential cluster's SQL endpoint (host + HTTP path), a ready ODBC connection
         string, and the Power BI Desktop steps to build a DirectQuery report on the sensitive data.
usage:   python scripts/get_connection_details.py [--cluster-name NAME] [--with-token]
"""

from __future__ import annotations

import argparse
import logging

from dbx_common import create_pat, get_client, odbc_connection_string, resolve_cluster_endpoint_or_exit

DEFAULT_CLUSTER = "confidential-compute-demo"


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cluster-name", default=DEFAULT_CLUSTER, help="Confidential cluster name")
    p.add_argument(
        "--with-token",
        action="store_true",
        help="Mint a 1-hour PAT and embed it in the printed ODBC string",
    )
    return p.parse_args()


def main() -> None:
    """Resolve the cluster endpoint and print connection details + Power BI steps."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = parse_args()
    w = get_client()
    ep = resolve_cluster_endpoint_or_exit(w, args.cluster_name)
    token = "<your-databricks-PAT>"
    if args.with_token:
        token, _ = create_pat(w, "confidential-demo-pbi", 3600)

    print("=== Databricks confidential cluster SQL endpoint ===")
    print(f"Server hostname : {ep.host}")
    print(f"HTTP path       : {ep.http_path}")
    print(f"Cluster id      : {ep.cluster_id}")
    print()
    print("=== ODBC connection string (Simba Spark) ===")
    print(odbc_connection_string(ep, token))
    print()
    print("=== Power BI Desktop (DirectQuery) ===")
    print("1. Get data > ODBC > paste the connection string above (or create a System DSN).")
    print("2. Pick DirectQuery so raw rows stay on the confidential cluster (only results transit).")
    print("3. Navigate to the sensitive table and load, then build your visuals.")


if __name__ == "__main__":
    main()
