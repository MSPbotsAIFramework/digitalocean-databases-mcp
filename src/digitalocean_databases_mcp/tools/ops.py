"""Backups, engine config, and read-only replicas."""

from urllib.parse import quote

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from digitalocean_databases_mcp.tools._common import ClientFactory, run_tool, strip_passwords


def register(mcp: FastMCP, client_factory: ClientFactory) -> None:
    @mcp.tool(meta={"category": "ops", "tags": ["digitalocean", "ops"]}, annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True))
    async def do_list_backups(cluster_id: str) -> str:
        """List available backups for a cluster. Empty on engines without backups (e.g. MongoDB).

        Args: cluster_id is the cluster to inspect.
        """

        async def call(client):
            body = await client.call("GET", f"/v2/databases/{quote(cluster_id, safe='')}/backups")
            return {"backups": (body or {}).get("backups", [])}

        return await run_tool(client_factory, call, "do_list_backups", {"cluster_id": cluster_id})

    @mcp.tool(meta={"category": "ops", "tags": ["digitalocean", "ops"]}, annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True))
    async def do_get_cluster_config(cluster_id: str) -> str:
        """Get a cluster's engine-specific configuration (e.g. PostgreSQL settings).

        Args: cluster_id is the cluster to inspect.
        """

        async def call(client):
            body = await client.call("GET", f"/v2/databases/{quote(cluster_id, safe='')}/config")
            return strip_passwords((body or {}).get("config", {}))

        return await run_tool(client_factory, call, "do_get_cluster_config", {"cluster_id": cluster_id})

    @mcp.tool(meta={"category": "ops", "tags": ["digitalocean", "ops"]}, annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True))
    async def do_list_replicas(cluster_id: str) -> str:
        """List read-only replicas of a cluster.

        Args: cluster_id is the primary cluster to inspect.
        """

        async def call(client):
            body = await client.call("GET", f"/v2/databases/{quote(cluster_id, safe='')}/replicas")
            return {"replicas": strip_passwords((body or {}).get("replicas", []))}

        return await run_tool(client_factory, call, "do_list_replicas", {"cluster_id": cluster_id})

    def register_lookup(name: str, collection: str, key: str, fields: tuple[str, ...]) -> None:
        @mcp.tool(
            name=name,
            description=f"Get a {key} by exact name in one database cluster. Excludes connection details.",
            annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True),
            meta={"category": collection, "tags": ["digitalocean", collection]},
        )
        async def lookup(cluster_id: str, resource_name: str) -> str:
            import re
            from uuid import UUID
            from urllib.parse import quote
            from digitalocean_databases_mcp.errors import envelope

            try:
                canonical = str(UUID(cluster_id))
            except ValueError:
                return envelope("invalid_argument", "A database cluster UUID is required.")
            if not re.fullmatch(r"[A-Za-z0-9_@. -]{1,255}", resource_name) or resource_name in (".", ".."):
                return envelope("invalid_argument", "Invalid resource name.")

            async def call(client):
                segment = quote(resource_name, safe="")
                data = await client.call("GET", f"/v2/databases/{canonical}/{collection}/{segment}")
                item = data[key]
                return {k: item[k] for k in fields if isinstance(item.get(k), (str, int, bool))}

            return await run_tool(client_factory, call, name, {"cluster_id": canonical})

    register_lookup("do_get_database", "dbs", "db", ("name",))
    register_lookup("do_get_user", "users", "user", ("name", "role"))
    register_lookup("do_get_connection_pool", "pools", "pool", ("name", "mode", "size", "db"))
    register_lookup("do_get_replica", "replicas", "replica", ("name", "status", "region", "size"))
