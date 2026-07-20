"""
purpose: create (or start) an all-purpose Databricks cluster on an Azure confidential-compute VM.
usage:   python scripts/create_confidential_cluster.py [--name NAME] [--node-type Standard_DC4ads_v6] [--photon]

The node type must be a "Confidential - *" category VM (AMD SEV-SNP). List options with:
    databricks clusters list-node-types -o json
Note: the region must offer the SKU AND the subscription must have quota for that VM family.
"""

from __future__ import annotations

import argparse
import logging

from databricks.sdk.service.compute import DataSecurityMode, RuntimeEngine

from dbx_common import find_cluster_id, get_client

_LOGGER = logging.getLogger(__name__)

DEFAULT_NAME = "confidential-compute-demo"
DEFAULT_NODE_TYPE = "Standard_DC4ads_v6"


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", default=DEFAULT_NAME, help="Cluster name")
    p.add_argument("--node-type", default=DEFAULT_NODE_TYPE, help="Confidential VM node type id")
    p.add_argument("--autotermination", type=int, default=60, help="Auto-termination minutes")
    p.add_argument("--photon", action="store_true", help="Enable the Photon runtime engine")
    return p.parse_args()


def main() -> None:
    """Create or start the confidential-compute cluster and print its id."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    w = get_client()

    existing = find_cluster_id(w, args.name)
    if existing:
        _LOGGER.info("Cluster '%s' already exists (%s); starting it...", args.name, existing)
        w.clusters.start(cluster_id=existing).result()
        cluster_id = existing
    else:
        me = w.current_user.me().user_name
        spark_version = w.clusters.select_spark_version(latest=True, long_term_support=True)
        _LOGGER.info(
            "Creating single-node cluster '%s' on %s (DBR %s)...",
            args.name,
            args.node_type,
            spark_version,
        )
        wait = w.clusters.create(
            cluster_name=args.name,
            spark_version=spark_version,
            node_type_id=args.node_type,
            num_workers=0,
            data_security_mode=DataSecurityMode.SINGLE_USER,
            single_user_name=me,
            autotermination_minutes=args.autotermination,
            runtime_engine=RuntimeEngine.PHOTON if args.photon else RuntimeEngine.STANDARD,
            spark_conf={
                "spark.databricks.cluster.profile": "singleNode",
                "spark.master": "local[*]",
            },
            custom_tags={"ResourceClass": "SingleNode", "purpose": "confidential-compute-demo"},
        )
        cluster_id = wait.result().cluster_id

    _LOGGER.info("Cluster is RUNNING. cluster_id=%s", cluster_id)
    print(cluster_id)


if __name__ == "__main__":
    main()
