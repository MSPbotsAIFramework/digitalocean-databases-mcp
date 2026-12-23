"""DigitalOcean Databases specifics for the common generated.py registrar (see its hook list)."""

UNTESTED = True  # no live account has called any generated tool

# Connection objects embed the database password and a URI that contains it; users carry passwords and access keys.
DROP_FIELDS = ("password", "uri", "access_key", "access_cert", "basic_auth_password", "basic_auth_username",
               "ui_connection", "standby_uri")
DROP_PATTERN = r"password|passwd|secret|token|api_?key|credential|private_?key|_uri$|^uri$|^(key|cert|url)$|_key$"

PAGING_PARAMS = (("per_page", "page"),)

_PW = "Returns a password / secret in plain text."
SECRET_TOOLS = {
    "do_databases_get_user": "[sensitive data: returns the user's password and, for Kafka, the access key and certificate in plain text; use only when the credential is needed]",
    "do_databases_get_cluster_metrics_credentials": "[sensitive data: returns the account-wide metrics endpoint basic-auth username and password in plain text]",
    "do_databases_add_user": "[sensitive data: the answer holds the new user's generated password in plain text; it is the only time this call shows it]",
    "do_databases_reset_auth": "[sensitive data: the answer holds the user's new password in plain text]",
}

EFFECTS = {
    "do_databases_create_cluster": "Changes: creates a new billable cluster that starts running at once. Can be removed with do_databases_destroy_cluster. Connection passwords are withheld; read them with do_databases_get_user.",
    "do_databases_destroy_cluster": "Deletes the cluster and ALL its data, users, databases and backups. Cannot be undone.",
    "do_databases_patch_config": "Changes: updates engine settings of the cluster; unlisted settings are kept. Some settings restart the nodes.",
    "do_databases_update_online_migration": "Changes: starts an online migration of data from another database into this cluster.",
    "do_databases_delete_online_migration": "Stops and removes the online migration. The data already copied stays; the migration cannot be resumed.",
    "do_databases_update_region": "Changes: migrates the cluster to another region (new connection details, downtime possible). Cannot be undone except by migrating back.",
    "do_databases_update_cluster_size": "Changes: resizes node size, node count or storage; billing changes and the cluster may restart. Shrinking is limited by the vendor.",
    "do_databases_update_firewall_rules": "Replaces the whole trusted-source list with the rules sent; rules left out are removed and access from those sources stops. Read the current list first.",
    "do_databases_update_do_settings": "Changes: overwrites the DigitalOcean-specific settings of the cluster.",
    "do_databases_update_maintenance_window": "Changes: overwrites the weekly maintenance window.",
    "do_databases_install_update": "Changes: installs the pending maintenance update now; the cluster may restart. Cannot be undone.",
    "do_databases_create_replica": "Changes: creates a read-only replica (billable). Can be removed with do_databases_destroy_replica.",
    "do_databases_destroy_replica": "Deletes the read-only replica. Cannot be undone; a new replica can be created but must resync.",
    "do_databases_promote_replica": "Changes: promotes the replica to a standalone cluster; replication stops. Cannot be undone.",
    "do_databases_add_user": "Changes: adds a database user; nothing is deleted. Removed with do_databases_delete_user.",
    "do_databases_delete_user": "Deletes the database user. Cannot be undone; the user can be recreated but gets a new password.",
    "do_databases_update_user": "Changes: updates the user's settings (for example ACLs or MySQL auth plugin); settings sent replace the old ones.",
    "do_databases_reset_auth": "Changes: replaces the user's password or auth plugin; the old password stops working at once and applications using it fail. Cannot be undone.",
    "do_databases_add": "Changes: creates a logical database in the cluster; nothing is deleted.",
    "do_databases_delete": "Deletes the logical database and ALL data in it. Cannot be undone except from a backup.",
    "do_databases_add_connection_pool": "Changes: creates a connection pool (PostgreSQL). Removed with do_databases_delete_connection_pool.",
    "do_databases_update_connection_pool": "Changes: overwrites the pool's settings (mode, size, database, user).",
    "do_databases_delete_connection_pool": "Deletes the connection pool; clients using it fail to connect. It can be created again.",
    "do_databases_update_eviction_policy": "Changes: overwrites the eviction policy of the Redis/Valkey cluster.",
    "do_databases_update_sql_mode": "Changes: overwrites the SQL mode of the MySQL cluster; it applies to new sessions.",
    "do_databases_update_major_version": "Changes: upgrades the cluster to a new major version. Cannot be undone; downgrading is not possible.",
    "do_databases_update_autoscale": "Changes: overwrites the storage autoscale settings; billing may grow.",
    "do_databases_create_kafka_topic": "Changes: creates a Kafka topic; nothing is deleted.",
    "do_databases_update_kafka_topic": "Changes: overwrites the partition and config settings of the topic.",
    "do_databases_delete_kafka_topic": "Deletes the Kafka topic and its messages. Cannot be undone.",
    "do_databases_create_logsink": "Changes: creates a log sink that forwards the cluster's logs to the configured destination.",
    "do_databases_update_logsink": "Changes: overwrites the log sink's configuration.",
    "do_databases_delete_logsink": "Deletes the log sink; log forwarding stops. It can be created again.",
    "do_databases_create_kafka_schema": "Changes: registers a new schema version under the subject.",
    "do_databases_delete_kafka_schema": "Deletes the schema subject and all its versions. Cannot be undone.",
    "do_databases_update_kafka_schema_config": "Changes: overwrites the global schema registry compatibility level.",
    "do_databases_update_kafka_schema_subject_config": "Changes: overwrites the compatibility level of one subject.",
    "do_databases_update_cluster_metrics_credentials": "Changes: replaces the account-wide metrics endpoint credentials; scrapers using the old ones fail. Cannot be undone.",
    "do_databases_delete_opensearch_index": "Deletes the OpenSearch index and its documents. Cannot be undone.",
}
for _n in ("do_databases_update_do_settings", "do_databases_update_maintenance_window", "do_databases_update_eviction_policy",
           "do_databases_update_connection_pool", "do_databases_update_user", "do_databases_patch_config", "do_databases_update_autoscale",
           "do_databases_update_logsink", "do_databases_update_kafka_schema_config", "do_databases_update_kafka_schema_subject_config",
           "do_databases_update_sql_mode", "do_databases_update_kafka_topic"):
    EFFECTS[_n] += " The previous values are not kept; they can be restored by sending them again."
for _n in ("do_databases_create_kafka_topic", "do_databases_add", "do_databases_create_logsink", "do_databases_create_kafka_schema"):
    EFFECTS[_n] += " Can be undone by deleting what was created."
EFFECTS["do_databases_create_logsink"] += " Credentials inside the sink config are withheld from answers."
ADDITIVE = ("do_databases_add_user", "do_databases_add", "do_databases_create_kafka_topic", "do_databases_create_kafka_schema",
            "do_databases_create_logsink", "do_databases_add_connection_pool")
OVERWRITES = ()
NOT_IDEMPOTENT = ("do_databases_reset_auth", "do_databases_install_update", "do_databases_update_cluster_size")
WRITE_KWARGS = {}
EMPTY_WRITE_UNKNOWN = False
