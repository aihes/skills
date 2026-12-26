#!/usr/bin/env python3
"""Comprehensive stdlib-only unit tests for miaoshou_cli.py."""

from __future__ import annotations

import io
import json
import os
import re
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

SKILL_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import miaoshou_cli as cli  # noqa: E402

# Construct synthetic test credentials dynamically so no static secret-like string exists in repo files.
DUMMY_KEY_ENV = "mcp_" + "env_unit_test_dummy_1111"
DUMMY_KEY_CFG = "mcp_" + "cfg_unit_test_dummy_2222"
DUMMY_KEY_DEF = "mcp_" + "def_unit_test_dummy_3333"


class FakeHTTPResponse:
    """Minimal context-manager stand-in for urllib.request.urlopen responses."""

    def __init__(
        self,
        body: bytes,
        status: int = 200,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self._body = body
        self.status = status
        msg = Message()
        for k, v in (headers or {}).items():
            msg[k] = v
        self.headers = msg

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "FakeHTTPResponse":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False


class ConfigLoadingTests(unittest.TestCase):
    def test_priority_env_over_config_and_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "custom.json"
            def_path = Path(tmp) / "default.json"
            cfg_path.write_text(json.dumps({"api_key": DUMMY_KEY_CFG, "url": "https://cfg.example/mcp"}), encoding="utf-8")
            def_path.write_text(json.dumps({"api_key": DUMMY_KEY_DEF, "url": "https://def.example/mcp"}), encoding="utf-8")

            cfg = cli.load_config(
                config_path=str(cfg_path),
                env={"MIAOSHOU_MCP_KEY": DUMMY_KEY_ENV, "MIAOSHOU_MCP_URL": "https://env.example/mcp"},
                default_config_path=def_path,
            )
            self.assertEqual(cfg.api_key, DUMMY_KEY_ENV)
            self.assertEqual(cfg.url, "https://env.example/mcp")
            self.assertEqual(cfg.source, "env:MIAOSHOU_MCP_KEY")

    def test_priority_explicit_config_over_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "custom.json"
            def_path = Path(tmp) / "default.json"
            cfg_path.write_text(
                json.dumps({"api_key": DUMMY_KEY_CFG, "url": "https://cfg.example/mcp", "header": "X-Custom-Key"}),
                encoding="utf-8",
            )
            def_path.write_text(json.dumps({"api_key": DUMMY_KEY_DEF}), encoding="utf-8")

            cfg = cli.load_config(
                config_path=str(cfg_path),
                env={},
                default_config_path=def_path,
            )
            self.assertEqual(cfg.api_key, DUMMY_KEY_CFG)
            self.assertEqual(cfg.url, "https://cfg.example/mcp")
            self.assertEqual(cfg.header, "X-Custom-Key")

    def test_priority_default_file_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            def_path = Path(tmp) / "miaoshou-mcp.json"
            def_path.write_text(json.dumps({"api_key": DUMMY_KEY_DEF}), encoding="utf-8")

            cfg = cli.load_config(config_path=None, env={}, default_config_path=def_path)
            self.assertEqual(cfg.api_key, DUMMY_KEY_DEF)
            self.assertEqual(cfg.url, cli.DEFAULT_MCP_URL)
            self.assertEqual(cfg.header, cli.DEFAULT_MCP_HEADER)

    def test_missing_credentials_shows_bilingual_guide(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nope.json"
            with self.assertRaises(cli.ConfigError) as ctx:
                cli.load_config(config_path=None, env={}, default_config_path=missing)
            msg = str(ctx.exception)
            self.assertIn("MCP管理", msg)
            self.assertIn("MIAOSHOU_MCP_KEY", msg)
            self.assertIn("https://j.erp.91miaoshou.com/mcp", msg)


class ProtocolClientTests(unittest.TestCase):
    def _make_config(self) -> cli.MiaoshouConfig:
        return cli.MiaoshouConfig(
            url="https://j.erp.91miaoshou.com/mcp",
            header="X-Mcp-Key",
            api_key=DUMMY_KEY_ENV,
            source="test",
        )

    def test_json_response_and_session_id_propagation(self) -> None:
        captured_requests: List[Dict[str, Any]] = []

        def fake_opener(req: Any, timeout: float = 30.0) -> FakeHTTPResponse:
            payload = json.loads(req.data.decode("utf-8"))
            captured_requests.append(
                {
                    "headers": {k.lower(): v for k, v in req.header_items()},
                    "payload": payload,
                }
            )
            method = payload.get("method")
            if method == "initialize":
                body = json.dumps({"jsonrpc": "2.0", "id": payload["id"], "result": {"serverInfo": {"name": "ms"}}}).encode()
                return FakeHTTPResponse(body, status=200, headers={"Content-Type": "application/json", "Mcp-Session-Id": "sess-abc-123"})
            if method == "notifications/initialized":
                return FakeHTTPResponse(b"", status=202, headers={})
            if method == "tools/call":
                body = json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": payload["id"],
                        "result": {"content": [{"type": "text", "text": "ok"}], "isError": False},
                    }
                ).encode()
                return FakeHTTPResponse(body, status=200, headers={"Content-Type": "application/json"})
            raise AssertionError(f"Unexpected method: {method}")

        client = cli.MiaoshouMCPClient(self._make_config(), opener=fake_opener)
        res = client.invoke_business_tool("echo", {})
        self.assertEqual(res, "ok")
        self.assertEqual(client.session_id, "sess-abc-123")
        # Third request (tools/call) must carry Mcp-Session-Id and X-Mcp-Key
        call_req = captured_requests[2]
        self.assertEqual(call_req["headers"].get("mcp-session-id"), "sess-abc-123")
        self.assertEqual(call_req["headers"].get("x-mcp-key"), DUMMY_KEY_ENV)

    def test_sse_stream_response_parsing(self) -> None:
        def fake_opener(req: Any, timeout: float = 30.0) -> FakeHTTPResponse:
            payload = json.loads(req.data.decode("utf-8"))
            method = payload.get("method")
            if method == "initialize":
                sse = (
                    ": keep-alive comment\n"
                    "event: message\n"
                    f"data: {json.dumps({'jsonrpc': '2.0', 'id': payload['id'], 'result': {'protocolVersion': '2025-03-26'}})}\n\n"
                ).encode("utf-8")
                return FakeHTTPResponse(sse, status=200, headers={"Content-Type": "text/event-stream; charset=utf-8", "Mcp-Session-Id": "sse-999"})
            if method == "notifications/initialized":
                return FakeHTTPResponse(b"", status=204, headers={})
            if method == "tools/call":
                inner_json = json.dumps({"total": 1, "list": [{"shopId": 1001, "shopName": "Demo Ozon"}]})
                rpc_resp = {
                    "jsonrpc": "2.0",
                    "id": payload["id"],
                    "result": {"content": [{"type": "text", "text": inner_json}], "isError": False},
                }
                # Include a progress notification before the actual response
                sse = (
                    "event: message\n"
                    'data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progress":50}}\n\n'
                    "event: message\n"
                    f"data: {json.dumps(rpc_resp)}\n\n"
                ).encode("utf-8")
                return FakeHTTPResponse(sse, status=200, headers={"Content-Type": "text/event-stream"})
            raise AssertionError(f"Unexpected method: {method}")

        client = cli.MiaoshouMCPClient(self._make_config(), opener=fake_opener)
        res = client.invoke_business_tool("productShopGetShopList", {"platform": "ozon", "pageNo": 1, "pageSize": 20})
        self.assertIsInstance(res, dict)
        self.assertEqual(res["total"], 1)
        self.assertEqual(res["list"][0]["shopId"], 1001)

    def test_http_error_redacts_secrets(self) -> None:
        def failing_opener(req: Any, timeout: float = 30.0) -> FakeHTTPResponse:
            raw_err = f"Auth failed for X-Mcp-Key: {DUMMY_KEY_ENV} (api_key='{DUMMY_KEY_CFG}')".encode("utf-8")
            raise urllib.error.HTTPError(
                url=req.full_url,
                code=401,
                msg="Unauthorized",
                hdrs=Message(),
                fp=io.BytesIO(raw_err),
            )

        client = cli.MiaoshouMCPClient(self._make_config(), opener=failing_opener)
        with self.assertRaises(cli.McpProtocolError) as ctx:
            client.invoke_business_tool("echo", {})
        msg = str(ctx.exception)
        self.assertNotIn(DUMMY_KEY_ENV, msg)
        self.assertNotIn(DUMMY_KEY_CFG, msg)
        self.assertIn("***REDACTED***", msg)
        self.assertIn("401", msg)

    def test_mcp_is_error_raises_tool_error(self) -> None:
        def error_opener(req: Any, timeout: float = 30.0) -> FakeHTTPResponse:
            payload = json.loads(req.data.decode("utf-8"))
            if payload.get("method") == "initialize":
                return FakeHTTPResponse(
                    json.dumps({"jsonrpc": "2.0", "id": payload["id"], "result": {}}).encode(),
                    headers={"Content-Type": "application/json"},
                )
            if payload.get("method") == "notifications/initialized":
                return FakeHTTPResponse(b"", status=202)
            return FakeHTTPResponse(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": payload["id"],
                        "result": {
                            "content": [{"type": "text", "text": f"Invalid params for {DUMMY_KEY_ENV}"}],
                            "isError": True,
                        },
                    }
                ).encode(),
                headers={"Content-Type": "application/json"},
            )

        client = cli.MiaoshouMCPClient(self._make_config(), opener=error_opener)
        with self.assertRaises(cli.McpToolError) as ctx:
            client.invoke_business_tool("orderPackageFetchSearchPackageList", {"page": 1, "pageSize": 10})
        self.assertNotIn(DUMMY_KEY_ENV, str(ctx.exception))
        self.assertIn("***REDACTED***", str(ctx.exception))


class WriteGuardrailTests(unittest.TestCase):
    def test_write_tools_blocked_by_default(self) -> None:
        write_tools = [
            "orderPackageShipPackageShipPackages",
            "orderPackageLogisticsApply",
            "orderPackageLogisticsBatchApply",
            "orderPackageLogisticsGetWaybill",
            "orderPackageLogisticsBatchGetWaybill",
            "orderPackageLogisticsSaveLogisticsAgentProduct",
            "orderPackageBaseInfoModifySaveSellerNote",
            "orderItemCustomsDeclarationBatchSaveCustomDeclaration",
            "productCollectBoxOzonSaveMoveCollectTask",
            "productCollectBoxOzonCreateCollectBoxItem",
            "productCollectBoxOzonSaveSiteDetailData",
            "productCommonCollectBoxBatchDeleteCommonCollectBoxDetail",
            "productCommonCollectBoxFetchItem",
            "productCommonCollectBoxClaimed",
            "ewmGoodsPurchaseOrderOperateAddGoodsPurchaseOrder",
            "ewmGoodsPurchaseOrderOperateBatchAdd1688GoodsPurchaseOrder",
            "batchAdd1688GoodsPurchaseOrderByGoodsPurchaseOrderIds",
            "ewmGoodsPurchaseOrderOperateCancelGoodsPurchaseOrder",
            "ewmGoodsPurchaseOrderOperateUpdateGoodsPurchaseOrder",
            "updateGoodsPurchaseOrderOuterShipping",
            "customPublishProduct",
            "submitPaymentOrder",
            "paySupplierInvoice",
            "mysteryOpaqueOperation",  # fail-safe unknown without read verb
        ]
        for tool in write_tools:
            is_write, reason = cli.classify_tool_access(tool)
            self.assertTrue(is_write, f"Expected {tool} to be write-guarded, got read-only ({reason})")

    def test_readonly_tools_allowed(self) -> None:
        readonly_tools = [
            "echo",
            "productShopGetShopList",
            "getToolGroupList",
            "getToolListByGroup",
            "productCollectBoxOzonGetAccountSettingEditCurrency",
            "orderPackageFetchSearchPackageList",
            "orderPackageFetchGetPackageInfo",
            "orderPackageLogisticsGetTrackingList",
            "orderPurchaseOrderPurchaseRecordSearchList",
            "orderPurchaseOrderPurchaseRecordGetDetail",
            "resellAccountFetchSearchResellerAccountPage",
            "ewmGoodsPurchaseOrderFetchSearchGoodsPurchaseOrderPage",
            "orderDataProfitSearchOrderList",
            "orderDataGoodsSkuSaleSearchSaleList",
            "ewmWarehouseFetchSearchWarehousePage",
            "ewmThirdWarehouseFetchSearchThirdProviderAuthPage",
            "productCollectBoxOzonSearchCollectBoxDetailList",
            "productCommonCollectBoxGetCommonCollectBoxList",
        ]
        for tool in readonly_tools:
            is_write, reason = cli.classify_tool_access(tool)
            self.assertFalse(is_write, f"Expected {tool} to be read-only, got blocked ({reason})")

    def test_cli_blocks_write_tool_without_confirm_and_makes_no_network_call(self) -> None:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with mock.patch.object(cli.MiaoshouMCPClient, "invoke_business_tool") as mocked_invoke:
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                code = cli.main(
                    [
                        "call",
                        "orderPackageShipPackageShipPackages",
                        "--params",
                        json.dumps({"opOrderPackageIds": [12345], "api_key": DUMMY_KEY_ENV}),
                        "--json",
                    ]
                )
        self.assertEqual(code, 2)
        mocked_invoke.assert_not_called()
        err_payload = json.loads(err_buf.getvalue())
        self.assertTrue(err_payload["blocked"])
        self.assertEqual(err_payload["tool"], "orderPackageShipPackageShipPackages")
        self.assertEqual(err_payload["params_preview"]["api_key"], "***REDACTED***")
        self.assertNotIn(DUMMY_KEY_ENV, err_buf.getvalue())

    def test_nested_calltool_bypass_is_blocked(self) -> None:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with mock.patch.object(cli.MiaoshouMCPClient, "invoke_business_tool") as mocked_invoke:
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                code = cli.main(
                    [
                        "call",
                        "callTool",
                        "--params",
                        json.dumps(
                            {
                                "toolName": "orderPackageLogisticsApply",
                                "params": {"opOrderPackageId": 999},
                            }
                        ),
                    ]
                )
        self.assertEqual(code, 2)
        mocked_invoke.assert_not_called()
        self.assertIn("orderPackageLogisticsApply", err_buf.getvalue())

    def test_write_tool_allowed_with_confirm_write(self) -> None:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        dummy_cfg = cli.MiaoshouConfig(url=cli.DEFAULT_MCP_URL, header="X-Mcp-Key", api_key=DUMMY_KEY_ENV, source="test")
        with mock.patch.object(cli, "load_config", return_value=dummy_cfg), mock.patch.object(
            cli.MiaoshouMCPClient, "invoke_business_tool", return_value={"ok": True}
        ) as mocked_invoke:
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                code = cli.main(
                    [
                        "call",
                        "orderPackageBaseInfoModifySaveOrderPackageAppNote",
                        "--params",
                        '{"opOrderPackageId": 1, "appNote": "test", "isRsyncToForwarder": 0}',
                        "--confirm-write",
                        "--json",
                    ]
                )
        self.assertEqual(code, 0)
        mocked_invoke.assert_called_once()
        self.assertEqual(json.loads(out_buf.getvalue()), {"ok": True})

    def test_dry_run_skips_network_and_redacts(self) -> None:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with mock.patch.object(cli.MiaoshouMCPClient, "invoke_business_tool") as mocked_invoke:
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                code = cli.main(
                    [
                        "call",
                        "orderPackageLogisticsApply",
                        "--params",
                        json.dumps({"opOrderPackageId": 777, "token": DUMMY_KEY_ENV}),
                        "--dry-run",
                    ]
                )
        self.assertEqual(code, 0)
        mocked_invoke.assert_not_called()
        preview = json.loads(out_buf.getvalue())
        self.assertTrue(preview["dry_run"])
        self.assertEqual(preview["access_classification"], "write-guarded")
        self.assertEqual(preview["headers"]["X-Mcp-Key"], "***REDACTED***")
        self.assertEqual(preview["jsonrpc_request"]["params"]["arguments"]["params"]["token"], "***REDACTED***")
        self.assertNotIn(DUMMY_KEY_ENV, out_buf.getvalue())


class ShortcutCommandTests(unittest.TestCase):
    def _run_dry_run(self, argv: List[str]) -> Dict[str, Any]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            code = cli.main(argv + ["--dry-run"])
        self.assertEqual(code, 0, msg=f"CLI failed for {argv}: {err_buf.getvalue()}")
        return json.loads(out_buf.getvalue())

    def test_all_shortcuts_map_to_real_tools_and_params(self) -> None:
        # ping
        p = self._run_dry_run(["ping"])
        self.assertEqual(p["jsonrpc_request"]["params"]["name"], "echo")

        # shops
        p = self._run_dry_run(["shops", "--platform", "ozon", "--page", "2", "--page-size", "50"])
        self.assertEqual(p["jsonrpc_request"]["params"]["name"], "productShopGetShopList")
        self.assertEqual(p["jsonrpc_request"]["params"]["arguments"], {"platform": "ozon", "pageNo": 2, "pageSize": 50})

        # packages & orders alias
        for cmd in ("packages", "orders"):
            p = self._run_dry_run([cmd, "--platform", "ozon", "--shop-ids", "101,102", "--page", "1", "--page-size", "20"])
            self.assertEqual(p["target_tool"], "orderPackageFetchSearchPackageList")
            self.assertEqual(p["jsonrpc_request"]["params"]["arguments"]["params"]["shopIds"], [101, 102])

        p = self._run_dry_run(["packages", "--package-id", "88888"])
        self.assertEqual(p["target_tool"], "orderPackageFetchGetPackageInfo")
        self.assertEqual(p["jsonrpc_request"]["params"]["arguments"]["params"], {"opOrderPackageId": 88888})

        # resell-accounts
        p = self._run_dry_run(["resell-accounts", "--page", "1", "--page-size", "10"])
        self.assertEqual(p["target_tool"], "resellAccountFetchSearchResellerAccountPage")

        p = self._run_dry_run(["resell-accounts", "--account-id", "55"])
        self.assertEqual(p["target_tool"], "resellAccountFetchGetResellerAccountAddressList")

        # purchase-records
        p = self._run_dry_run(["purchase-records", "--purchase-platform", "1688", "--abnormal-only"])
        self.assertEqual(p["target_tool"], "orderPurchaseOrderPurchaseRecordSearchList")
        self.assertEqual(p["jsonrpc_request"]["params"]["arguments"]["params"]["isFilterAbnormal"], 1)

        p = self._run_dry_run(["purchase-records", "--source", "purchase-orders"])
        self.assertEqual(p["target_tool"], "ewmGoodsPurchaseOrderFetchSearchGoodsPurchaseOrderPage")

        # warehouses
        p = self._run_dry_run(["warehouses", "--type", "self"])
        self.assertEqual(p["target_tool"], "ewmWarehouseFetchSearchWarehousePage")
        p = self._run_dry_run(["warehouses", "--type", "supplier"])
        self.assertEqual(p["target_tool"], "ewmWarehouseFetchSupplierWarehouseList")
        p = self._run_dry_run(["warehouses", "--type", "third-auth"])
        self.assertEqual(p["target_tool"], "ewmThirdWarehouseFetchSearchThirdProviderAuthPage")
        p = self._run_dry_run(["warehouses", "--type", "platform", "--platform-type", "FBA"])
        self.assertEqual(p["target_tool"], "ewmThirdWarehouseFetchSearchPlatformWarehousePage")
        self.assertEqual(p["jsonrpc_request"]["params"]["arguments"]["params"]["platformWarehouseType"], "FBA")

        # ozon-profit
        p = self._run_dry_run(
            ["ozon-profit", "--mode", "item", "--shop-ids", "123", "--from", "2026-01-01", "--to", "2026-01-31"]
        )
        self.assertEqual(p["target_tool"], "orderDataProfitSearchOrderAndItemList")
        self.assertEqual(p["jsonrpc_request"]["params"]["arguments"]["params"]["shopIds"], [123])

        # sales
        p = self._run_dry_run(["sales", "--mode", "sku", "--shop-ids", "123", "--start", "2026-01-01", "--end", "2026-01-31"])
        self.assertEqual(p["target_tool"], "orderDataGoodsSkuSaleSearchSaleList")
        p = self._run_dry_run(["sales", "--mode", "daily", "--shop-ids", "123", "--start", "2026-01-01", "--end", "2026-01-31"])
        self.assertEqual(p["target_tool"], "orderDataOrderStatSearchDtStat")

        # collect-box
        p = self._run_dry_run(["collect-box", "--scope", "ozon", "--status", "notPublished"])
        self.assertEqual(p["target_tool"], "productCollectBoxOzonSearchCollectBoxDetailList")
        p = self._run_dry_run(["collect-box", "--scope", "common", "--tab", "noClaimed"])
        self.assertEqual(p["target_tool"], "productCommonCollectBoxGetCommonCollectBoxList")

    def test_validation_rejects_out_of_range_page_size(self) -> None:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            code = cli.main(["packages", "--page-size", "5", "--dry-run"])
        self.assertEqual(code, 1)
        self.assertIn("between 10 and 200", err_buf.getvalue())

    def test_global_json_flag_works_before_and_after_subcommand(self) -> None:
        dummy_cfg = cli.MiaoshouConfig(url=cli.DEFAULT_MCP_URL, header="X-Mcp-Key", api_key=DUMMY_KEY_ENV, source="test")
        for argv in (["--json", "ping"], ["ping", "--json"]):
            out_buf = io.StringIO()
            with mock.patch.object(cli, "load_config", return_value=dummy_cfg), mock.patch.object(
                cli.MiaoshouMCPClient, "invoke_business_tool", return_value="ok"
            ):
                with redirect_stdout(out_buf):
                    code = cli.main(argv)
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out_buf.getvalue()), "ok")

    def test_readable_formatters_for_miaoshou_envelopes(self) -> None:
        shops_data = {
            "result": "success",
            "data": {
                "shopList": [
                    {"shopId": 10001, "shopNick": "DemoStore", "platform": "ozon", "site": "OZON", "status": "normal"}
                ]
            },
        }
        out = cli.format_readable("shops", shops_data)
        self.assertIn("DemoStore", out)
        self.assertIn("10001", out)

        resell_data = {
            "result": "success",
            "data": {
                "total": 1,
                "resellerAccountList": [
                    {"resellerAccountId": "501", "platform": "1688", "resellerAccount": "demo_buyer", "authStatus": "normal"}
                ],
            },
        }
        out = cli.format_readable("resell-accounts", resell_data)
        self.assertIn("demo_buyer", out)
        self.assertIn("1688", out)

        pkg_data = {
            "result": "success",
            "data": {
                "total": 1,
                "orderPackageList": [
                    {
                        "opOrderPackageId": 9001,
                        "platform": "ozon",
                        "shopId": 10001,
                        "appPackageStatusText": "待处理",
                        "orderInfo": {"platformOrderSn": "DEMO-0001-1", "gmtOrderStart": "2026-01-01 10:00:00"},
                    }
                ],
            },
        }
        out = cli.format_readable("packages", pkg_data)
        self.assertIn("9001", out)
        self.assertIn("DEMO-0001-1", out)
        self.assertIn("待处理", out)

        wh_data = {
            "result": "success",
            "data": {
                "total": 1,
                "providerAuthList": [
                    {"thirdWarehouseProviderAuthId": "701", "providerName": "DemoForwarder", "providerCode": "demo_fwd", "status": "enable"}
                ],
            },
        }
        out = cli.format_readable("warehouses", wh_data)
        self.assertIn("DemoForwarder", out)


class ZeroSecretScanTests(unittest.TestCase):
    def test_no_real_secrets_in_skill_directory(self) -> None:
        # Match realistic Miaoshou keys (mcp_ followed by 12+ alphanumeric/underscore/dash chars)
        # Excluding harmless placeholder "mcp_your_key_here" in documentation.
        pattern = re.compile(r"\bmcp_[A-Za-z0-9_\-]{12,}\b")
        allowed_placeholders = {"mcp_your_key_here"}
        findings: List[str] = []

        for path in SKILL_ROOT.rglob("*"):
            if path.is_dir() or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for match in pattern.finditer(text):
                token = match.group(0)
                if token not in allowed_placeholders:
                    findings.append(f"{path.relative_to(SKILL_ROOT)}: matched secret-like token")

        self.assertEqual(findings, [], msg=f"Potential secrets found in skill files: {findings}")


if __name__ == "__main__":
    unittest.main()
