"""
purpose: shared Databricks helpers for the confidential-compute demo (client, endpoint, ODBC, PAT).
usage:   imported by the other scripts in scripts/; not run directly.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import DatabricksError

_LOGGER = logging.getLogger(__name__)

SIMBA_DRIVER = "Simba Spark ODBC Driver"


@dataclass
class Endpoint:
    """SQL endpoint coordinates for a Databricks all-purpose cluster."""

    host: str  # e.g. adb-<workspace-id>.<n>.azuredatabricks.net (no scheme)
    org_id: str  # e.g. 1234567890123456
    cluster_id: str
    http_path: str  # sql/protocolv1/o/<org_id>/<cluster_id>


def get_client() -> WorkspaceClient:
    """Return a WorkspaceClient using the ambient Databricks CLI auth (DEFAULT profile)."""
    return WorkspaceClient()


def host_without_scheme(w: WorkspaceClient) -> str:
    """Return the workspace hostname without the http(s):// scheme or trailing slash."""
    return w.config.host.replace("https://", "").replace("http://", "").rstrip("/")


def org_id_from_host(host: str) -> str:
    """Extract the workspace/org id from a host like adb-<orgid>.<n>.azuredatabricks.net."""
    return host.split(".")[0].removeprefix("adb-")


def build_endpoint(w: WorkspaceClient, cluster_id: str) -> Endpoint:
    """Build the SQL Endpoint (host + HTTP path) for the given cluster."""
    host = host_without_scheme(w)
    org_id = org_id_from_host(host)
    return Endpoint(
        host=host,
        org_id=org_id,
        cluster_id=cluster_id,
        http_path=f"sql/protocolv1/o/{org_id}/{cluster_id}",
    )


def find_cluster_id(w: WorkspaceClient, name: str) -> str | None:
    """Return the cluster id for a cluster with the given name, or None if not found."""
    for c in w.clusters.list():
        if c.cluster_name == name:
            return c.cluster_id
    return None


def resolve_cluster_endpoint_or_exit(w: WorkspaceClient, cluster_name: str) -> Endpoint:
    """Resolve a cluster name to its SQL Endpoint, or log an error and exit(1) if not found."""
    cluster_id = find_cluster_id(w, cluster_name)
    if cluster_id is None:
        _LOGGER.error("Cluster '%s' not found. Create it first.", cluster_name)
        raise SystemExit(1)
    return build_endpoint(w, cluster_id)


def odbc_connection_string(ep: Endpoint, token: str, driver: str = SIMBA_DRIVER) -> str:
    """Build a DSN-less Simba Spark ODBC connection string for an all-purpose cluster."""
    return (
        f"Driver={{{driver}}};"
        f"Host={ep.host};"
        "Port=443;"
        "SSL=1;"
        "ThriftTransport=2;"
        "SparkServerType=3;"
        f"HTTPPath={ep.http_path};"
        "AuthMech=3;"
        "UID=token;"
        f"PWD={token};"
    )


def create_pat(w: WorkspaceClient, comment: str, lifetime_seconds: int = 3600) -> tuple[str, str]:
    """Create a short-lived personal access token. Returns (token_value, token_id)."""
    resp = w.tokens.create(comment=comment, lifetime_seconds=lifetime_seconds)
    return resp.token_value, resp.token_info.token_id


def bearer_token(w: WorkspaceClient) -> str:
    """Return the current Entra/OAuth bearer access token from the client's ambient auth."""
    return w.config.authenticate()["Authorization"].split(" ", 1)[1]


def odbc_connection_string_oauth(ep: Endpoint, access_token: str, driver: str = SIMBA_DRIVER) -> str:
    """Build a Simba Spark ODBC connection string using an Entra/OAuth token (AuthMech=11)."""
    return (
        f"Driver={{{driver}}};"
        f"Host={ep.host};"
        "Port=443;"
        "SSL=1;"
        "ThriftTransport=2;"
        "SparkServerType=3;"
        f"HTTPPath={ep.http_path};"
        "AuthMech=11;"
        "Auth_Flow=0;"
        f"Auth_AccessToken={access_token};"
    )


def delete_pat(w: WorkspaceClient, token_id: str) -> None:
    """Best-effort delete of a personal access token created for the demo."""
    try:
        w.tokens.delete(token_id=token_id)
    except DatabricksError as ex:
        _LOGGER.warning("Could not delete PAT %s: %s", token_id, ex)
