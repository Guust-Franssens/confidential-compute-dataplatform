"""
purpose: create and populate the demo's sensitive Unity Catalog table in-enclave, via the
         confidential cluster's SQL endpoint (Simba Spark ODBC). Data is born in confidential compute.
usage:   python scripts/seed_sensitive_data.py [--cluster-name NAME] [--catalog C --schema S --table T]
"""

from __future__ import annotations

import argparse
import logging
import sys

import pyodbc

from dbx_common import (
    create_pat,
    delete_pat,
    get_client,
    odbc_connection_string,
    resolve_cluster_endpoint_or_exit,
)

_LOGGER = logging.getLogger(__name__)

DEFAULT_CLUSTER = "confidential-compute-demo"
DEFAULT_CATALOG = "confidential_demo"
DEFAULT_SCHEMA = "sensitive"
DEFAULT_TABLE = "patients"
NUM_ROWS = 500


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cluster-name", default=DEFAULT_CLUSTER, help="Confidential cluster name")
    p.add_argument("--catalog", default=DEFAULT_CATALOG, help="Target Unity Catalog catalog")
    p.add_argument("--schema", default=DEFAULT_SCHEMA, help="Target schema")
    p.add_argument("--table", default=DEFAULT_TABLE, help="Target table")
    return p.parse_args()


def seed_statements(catalog: str, schema: str, table: str) -> list[str]:
    """Return the ordered Spark SQL statements that create and populate the sensitive table."""
    fq = f"{catalog}.{schema}.{table}"
    ctas = f"""CREATE OR REPLACE TABLE {fq} AS
SELECT
  id + 1 AS patient_id,
  concat('Patient_', lpad(cast(id + 1 AS string), 4, '0')) AS full_name,
  concat('BE', lpad(cast(cast(floor(rand() * 99) AS int) AS string), 2, '0'), '.',
         lpad(cast(cast(floor(rand() * 99) AS int) AS string), 2, '0'), '.',
         lpad(cast(cast(floor(rand() * 99) AS int) AS string), 2, '0'), '-',
         lpad(cast(cast(floor(rand() * 999) AS int) AS string), 3, '0')) AS national_id,
  element_at(array('Diabetes', 'Hypertension', 'Asthma', 'None', 'None', 'Depression', 'Cardiac'),
             cast(floor(rand() * 7) + 1 AS int)) AS diagnosis,
  round(rand() * 4000 + 800, 2) AS monthly_treatment_cost_eur,
  element_at(array('Brussels', 'Antwerp', 'Ghent', 'Bruges', 'Leuven', 'Liege'),
             cast(floor(rand() * 6) + 1 AS int)) AS city,
  (rand() < 0.15) AS high_risk_flag
FROM range({NUM_ROWS})"""
    return [
        f"CREATE CATALOG IF NOT EXISTS {catalog}",
        f"CREATE SCHEMA IF NOT EXISTS {catalog}.{schema}",
        ctas,
    ]


def main() -> None:
    """Seed the sensitive table over the confidential cluster's ODBC endpoint."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    w = get_client()

    ep = resolve_cluster_endpoint_or_exit(w, args.cluster_name)
    fq = f"{args.catalog}.{args.schema}.{args.table}"
    token, token_id = create_pat(w, "confidential-demo-seed", 3600)
    try:
        _LOGGER.info("Connecting to cluster SQL endpoint %s ...", ep.http_path)
        with pyodbc.connect(odbc_connection_string(ep, token), autocommit=True) as conn:
            cur = conn.cursor()
            for stmt in seed_statements(args.catalog, args.schema, args.table):
                _LOGGER.info("Executing: %s", stmt.split("\n", 1)[0])
                try:
                    cur.execute(stmt)
                except pyodbc.Error as ex:
                    if "MANAGED LOCATION" in str(ex) or "storage root" in str(ex):
                        _LOGGER.error(
                            "Catalog '%s' can't be auto-created (metastore has no default storage "
                            "root). Re-run with --catalog <an existing catalog you can write to>.",
                            args.catalog,
                        )
                        sys.exit(2)
                    raise
            cur.execute(f"SELECT COUNT(*) FROM {fq}")
            count = cur.fetchone()[0]
        _LOGGER.info("Seeded %s rows into %s (created inside confidential compute).", count, fq)
        print(fq)
    finally:
        delete_pat(w, token_id)


if __name__ == "__main__":
    main()
