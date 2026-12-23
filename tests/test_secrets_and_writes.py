"""Secrets stay out of ordinary tools, appear whole in their own tool; old and new writes are sent once."""
import json

import httpx
import pytest

from conftest import build_mcp, call, json_response
from test_generated import BY, _app, _args, _text, respx
from digitalocean_databases_mcp.tools import generated as G
from digitalocean_databases_mcp.tools.generated_ops import OPS

PW = "s3cr3t-Passw0rd"
URI = f"postgres://doadmin:{PW}@host.db.ondigitalocean.com:25060/defaultdb?sslmode=require"
CONN = {"host": "h", "port": 25060, "user": "doadmin", "password": PW, "uri": URI, "database": "defaultdb"}
CLUSTER = {"database": {"id": "c1", "name": "n", "connection": CONN, "private_connection": CONN,
                         "users": [{"name": "doadmin", "password": PW, "access_key": "KEY"}]}}
SECRET = {"do_databases_get_user", "do_databases_get_cluster_metrics_credentials", "do_databases_add_user", "do_databases_reset_auth"}


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["do_databases_get_cluster", "do_databases_list_users", "do_databases_get_replica",
                                  "do_databases_list_connection_pools", "do_databases_create_cluster"])
async def test_ordinary_tools_withhold_passwords_and_uris(name):
    op = BY[name]
    with respx.mock(assert_all_called=False) as mock:
        mock.route().mock(return_value=httpx.Response(200, json={**CLUSTER, "users": [CLUSTER["database"]["users"][0]],
                                                                  "replica": CLUSTER["database"], "pools": [{"name": "p", "connection": CONN}]}))
        out = _text(await _app().call_tool(name, _args(op)))
    assert PW not in out and "KEY" not in out and "ondigitalocean" not in out.split("uri")[-1][:0]
    assert "password" not in out and "uri" not in out


@pytest.mark.asyncio
async def test_secret_tool_returns_whole_answer_and_says_so():
    long_secret = "p" * 3000
    for name in SECRET:
        op = BY[name]
        tool = await _app().get_tool(name) if hasattr(_app(), "get_tool") else None
        with respx.mock(assert_all_called=False) as mock:
            mock.route().mock(return_value=httpx.Response(200, json={"user": {"name": "u", "password": long_secret, "access_key": "AK"},
                                                                      "basic_auth_username": "m", "basic_auth_password": long_secret}))
            out = _text(await _app().call_tool(name, _args(op)))
        assert long_secret in out, name  # never cut
    descriptions = {t.name: t.description for t in await _app().list_tools()}
    for name in SECRET:
        assert descriptions[name].startswith("Returns a password / secret in plain text."), name
        assert "[not yet tested with a live account]" in descriptions[name]
    assert not [n for n, d in descriptions.items() if d.startswith("Returns a password") and n not in SECRET]
    assert set(G.SECRET_TOOLS) == SECRET


@pytest.mark.asyncio
async def test_secret_not_in_error_or_logs(caplog):
    op = BY["do_databases_get_user"]
    with respx.mock(assert_all_called=False) as mock:
        mock.route().mock(return_value=httpx.Response(500, json={"message": "boom"}))
        out = _text(await _app().call_tool(op["name"], _args(op)))
    assert PW not in out and PW not in caplog.text


@pytest.mark.asyncio
async def test_descriptions_say_what_changes():
    descriptions = {t.name: t.description for t in await _app().list_tools()}
    for op in OPS:
        d = descriptions[op["name"]]
        if op["method"] == "DELETE":
            assert "Cannot be undone" in d or "can be created again" in d or "can be recreated" in d or "cannot be resumed" in d or "stays" in d, op["name"]
        if op["cls"] in ("write", "high_risk"):
            assert "[not yet tested with a live account]" in d and ("Changes:" in d or "Deletes" in d or "Replaces" in d or "Stops" in d), op["name"]


# ---- old hand-written tools

def _count(handler_status, body=None, headers=None, raise_exc=None):
    seen = []

    def handler(req):
        seen.append(req)
        if raise_exc:
            raise raise_exc("boom", request=req)
        return json_response(handler_status, body, headers) if body is not None else httpx.Response(handler_status, headers=headers or {})

    return seen, handler


@pytest.mark.asyncio
@pytest.mark.parametrize("tool,args", [
    ("do_destroy_cluster", {"cluster_id": "c1"}),
    ("do_remove_user", {"cluster_id": "c1", "username": "u"}),
    ("do_remove_database", {"cluster_id": "c1", "db_name": "d"}),
    ("do_resize_cluster", {"cluster_id": "c1", "size": "s", "num_nodes": 2}),
    ("do_create_cluster", {"name": "n", "engine": "pg", "region": "nyc1", "size": "s"}),
    ("do_add_user", {"cluster_id": "c1", "username": "u"}),
    ("do_add_database", {"cluster_id": "c1", "db_name": "d"}),
    ("do_update_firewall_rules", {"cluster_id": "c1", "rules": []}),
])
@pytest.mark.parametrize("kind", ["500", "302", "html200", "timeout", "disconnect"])
async def test_old_writes_unknown_outcome_sent_once(tool, args, kind):
    if kind == "500":
        seen, h = _count(500, {"message": "x"})
    elif kind == "302":
        seen, h = _count(302, headers={"location": "https://evil.example/"})
    elif kind == "html200":
        seen = []

        def h(req):
            seen.append(req)
            return httpx.Response(200, text="<html>ok</html>")
    elif kind == "timeout":
        seen, h = _count(0, raise_exc=httpx.ReadTimeout)
    else:
        seen, h = _count(0, raise_exc=httpx.ConnectError)
    data = await call(build_mcp(h), tool, args)
    assert len(seen) == 1
    assert data["error"]["retryable"] is False and "may already have been carried out" in data["error"]["message"]


@pytest.mark.asyncio
async def test_old_write_429_not_carried_out_and_4xx_reason():
    seen, h = _count(429, {"message": "slow"}, {"retry-after": "1"})
    data = await call(build_mcp(h), "do_destroy_cluster", {"cluster_id": "c1"})
    assert len(seen) == 1 and data["error"]["retryable"] is True and "Not carried out" in data["error"]["message"]
    seen, h = _count(422, {"message": "bad size"})
    data = await call(build_mcp(h), "do_resize_cluster", {"cluster_id": "c1", "size": "s", "num_nodes": 2})
    assert data["error"]["message"] == "bad size" and data["error"]["retryable"] is False


@pytest.mark.asyncio
async def test_old_read_still_retries():
    seen, h = _count(500, {"message": "x"})
    data = await call(build_mcp(h), "do_get_cluster", {"cluster_id": "c1"})
    assert len(seen) > 1 and data["error"]["retryable"] is True


@pytest.mark.asyncio
async def test_old_tools_strip_uri_password_and_users_keys():
    body = {**CLUSTER, "users": [{"name": "u", "password": PW}], "replicas": [{"name": "r", "connection": CONN}],
            "pools": [{"name": "p", "connection": CONN}], "config": {}}
    mcp = build_mcp(lambda req: json_response(200, body))
    for tool, args in (("do_get_cluster", {"cluster_id": "c1"}), ("do_list_replicas", {"cluster_id": "c1"}),
                       ("do_list_connection_pools", {"cluster_id": "c1"}), ("do_create_cluster", {"name": "n", "engine": "pg", "region": "r", "size": "s"})):
        out = json.dumps(await call(mcp, tool, args))
        assert PW not in out and "access_key" not in out, tool


@pytest.mark.asyncio
async def test_old_path_traversal_refused():
    seen, h = _count(204)
    data = await call(build_mcp(h), "do_remove_user", {"cluster_id": "c1", "username": ".."})
    assert not seen and data["error"]["code"] == "invalid_argument"


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["do_databases_list_logsink", "do_databases_get_logsink", "do_databases_create_logsink"])
async def test_logsink_credentials_withheld(name):
    body = {"sinks": [{"sink_type": "elasticsearch", "config": {"url": "https://elastic:PW05@es.example:9200", "index_prefix": "x"}},
                      {"sink_type": "rsyslog", "config": {"server": "h", "key": "PW07-private", "cert": "c"}}]}
    with respx.mock(assert_all_called=False) as mock:
        mock.route().mock(return_value=httpx.Response(200, json={**body, "sink": body["sinks"][1]}))
        out = _text(await _app().call_tool(name, _args(BY[name])))
    assert "PW05" not in out and "PW07" not in out


@pytest.mark.asyncio
@pytest.mark.parametrize("value", ["abc/users/bob", "abc?force=1", "abc%2Fx", "a\\b"])
async def test_old_ids_cannot_change_the_endpoint(value):
    seen, h = _count(204)
    data = await call(build_mcp(h), "do_destroy_cluster", {"cluster_id": value})
    assert not seen or "%2F" not in seen[0].url.raw_path.decode() and seen[0].url.path.count("/") == 3, [str(r.url) for r in seen]
    if not seen:
        assert data["error"]["code"] == "invalid_argument"


@pytest.mark.asyncio
async def test_old_other_4xx_not_retryable_and_408_unknown():
    for st in (409, 412, 418):
        _, h = _count(st, {"message": "no"})
        d = await call(build_mcp(h), "do_resize_cluster", {"cluster_id": "c1", "size": "s", "num_nodes": 2})
        assert d["error"]["retryable"] is False and d["error"]["message"] == "no"
    _, h = _count(408, {"message": "slow"})
    d = await call(build_mcp(h), "do_resize_cluster", {"cluster_id": "c1", "size": "s", "num_nodes": 2})
    assert d["error"]["retryable"] is False and "may already have been carried out" in d["error"]["message"]


@pytest.mark.asyncio
@pytest.mark.parametrize("name", [o["name"] for o in OPS if o["method"] != "GET"])
async def test_generated_write_empty_200_unknown_but_204_ok(name):
    for status, unknown in ((200, True), (204, False)):
        with respx.mock(assert_all_called=False) as mock:
            route = mock.route().mock(return_value=httpx.Response(status))
            out = _text(await _app().call_tool(name, _args(BY[name])))
        assert route.call_count == 1
        if unknown:
            assert "may already have been carried out" in out and '"retryable": false' in out.replace('":false', '": false'), out
        else:
            assert "may already have been carried out" not in out, out


@pytest.mark.asyncio
@pytest.mark.parametrize("tool,args", [
    ("do_destroy_cluster", {"cluster_id": "c1"}),
    ("do_remove_user", {"cluster_id": "c1", "username": "u"}),
    ("do_resize_cluster", {"cluster_id": "c1", "size": "s", "num_nodes": 2}),
])
async def test_old_write_empty_200_unknown(tool, args):
    seen, h = _count(200)
    d = await call(build_mcp(h), tool, args)
    assert len(seen) == 1 and d["error"]["retryable"] is False and "may already have been carried out" in d["error"]["message"]
