#!/usr/bin/env python3
"""Miaoshou ERP Streamable HTTP MCP CLI (zero third-party dependencies).

Provides safe, agent-friendly access to Miaoshou ERP's official Streamable HTTP
MCP gateway (https://j.erp.91miaoshou.com/mcp) using only the Python 3 standard
library.

Credential loading priority:
  1. Environment variable MIAOSHOU_MCP_KEY (and optional MIAOSHOU_MCP_URL / MIAOSHOU_MCP_HEADER)
  2. CLI argument --config <path>
  3. Default local file ~/.local/share/miaoshou-ops/miaoshou-mcp.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

DEFAULT_MCP_URL = "https://j.erp.91miaoshou.com/mcp"
DEFAULT_MCP_HEADER = "X-Mcp-Key"
DEFAULT_CONFIG_PATH = Path.home() / ".local" / "share" / "miaoshou-ops" / "miaoshou-mcp.json"
DEFAULT_TIMEOUT = 30.0
MCP_PROTOCOL_VERSION = "2025-03-26"
CLIENT_NAME = "miaoshou-erp-cli"
CLIENT_VERSION = "1.0.0"

TOP_LEVEL_META_TOOLS = frozenset(
    {
        "echo",
        "productShopGetShopList",
        "getToolGroupList",
        "getToolListByGroup",
        "callTool",
    }
)

# Verified read-only tools from the official Miaoshou MCP catalog.
KNOWN_READONLY_TOOLS = frozenset(
    {
        # Top-level meta tools
        "echo",
        "productShopGetShopList",
        "getToolGroupList",
        "getToolListByGroup",
        # Ozon & Common Collect Box (read-only)
        "productCollectBoxOzonGetCategoryList",
        "productCollectBoxOzonGetSiteCollectItemInfo",
        "productCollectBoxOzonGetAccountSettingEditCurrency",
        "productCollectBoxOzonGetShopWarehouseInfoList",
        "productCollectBoxOzonSearchCollectBoxDetailList",
        "productCollectBoxOzonGetCategoryAttributes",
        "productCollectBoxOzonSearchMoveCollectList",
        "productCommonCollectBoxGetCommonCollectBoxDetail",
        "productCommonCollectBoxGetCommonCollectBoxList",
        # Packages / Logistics (read-only; waybill generation/fetch stays write-guarded)
        "orderPackageFetchGetPackageInfo",
        "orderPackageFetchSearchPackageList",
        "orderPackageLogisticsGetTrackingList",
        "orderLogisticsAgentManageGetEnableOfflineProductList",
        "orderLogisticsAgentManageGetEnableOnlineProductList",
        # Purchase records & purchase orders (read-only)
        "orderPurchaseOrderPurchaseRecordGetDetail",
        "orderPurchaseOrderPurchaseRecordSearchList",
        "ewmGoodsPurchaseOrderFetchSearchGoodsPurchaseOrderPage",
        "searchGoodsPurchaseOrderReceivePage",
        "searchGoodsPurchaseSuggestPage",
        "ewmSupplierFetchGetAli1688ItemBySourceUrl",
        # Resell accounts (read-only)
        "resellAccountFetchGetResellerAccountAddressList",
        "resellAccountFetchSearchResellerAccountPage",
        # Data / Profit / Sales (read-only)
        "orderDataOrderStatSearchDtStat",
        "orderDataOrderStatSearchItemStatList",
        "orderDataProfitSearchOrderAndItemList",
        "orderDataProfitSearchOrderList",
        "orderDataGoodsSkuSaleSearchSaleList",
        # Warehouses (read-only)
        "ewmWarehouseFetchSearchWarehousePage",
        "ewmWarehouseFetchSupplierWarehouseList",
        "ewmThirdWarehouseFetchSearchPlatformWarehousePage",
        "ewmThirdWarehouseFetchSearchThirdProviderAuthPage",
    }
)

# Tokens that ALWAYS trigger write protection even if "get"/"fetch" also appears.
FORCE_WRITE_TOKENS = frozenset(
    {
        "waybill",
        "ship",
        "shipping",
        "shipment",
        "apply",
        "save",
        "create",
        "add",
        "update",
        "edit",
        "modify",
        "delete",
        "del",
        "remove",
        "cancel",
        "finish",
        "publish",
        "submit",
        "pay",
        "payment",
        "operate",
        "claim",
        "claimed",
        "audit",
        "approve",
        "reject",
        "bind",
        "unbind",
        "upload",
        "import",
        "push",
        "sync",
        "rsync",
        "print",
        "refund",
        "move",
        "transfer",
        "merge",
        "split",
        "deliver",
        "delivery",
        "write",
        "put",
        "post",
        "patch",
        "set",
        "reset",
        "close",
        "enable",
        "disable",
        "toggle",
        "send",
        "place",
        "deduct",
        "lock",
        "unlock",
        "stockin",
        "stockout",
        "outbound",
        "inbound",
    }
)

# Explicit multi-token or compound substrings that indicate write/mutating actions.
FORCE_WRITE_SUBSTRINGS = (
    "fetchitem",  # productCommonCollectBoxFetchItem scrapes & creates collect-box records
    "placeorder",
    "createorder",
    "submitorder",
    "payorder",
    "cancelorder",
    "shippackage",
    "applywaybill",
    "getwaybill",
    "batchapply",
)

READ_VERB_TOKENS = frozenset(
    {
        "get",
        "search",
        "list",
        "query",
        "stat",
        "info",
        "detail",
        "page",
        "count",
        "check",
        "echo",
        "fetch",
        "find",
        "lookup",
        "describe",
    }
)

SENSITIVE_PARAM_KEYS = frozenset(
    {
        "api_key",
        "apikey",
        "x-mcp-key",
        "x_mcp_key",
        "mcp_key",
        "token",
        "access_token",
        "secret",
        "password",
        "passwd",
        "authorization",
        "cookie",
    }
)

CONFIG_GUIDE = """未找到妙手 ERP MCP 凭据 / Miaoshou ERP MCP credentials not configured.

获取方式 / How to obtain your MCP Key:
  登录妙手 ERP 后台 → 更多 → 系统管理 → MCP管理 → 开启并生成配置（复制 X-Mcp-Key）
  Log in to Miaoshou ERP → More → System Management → MCP Management → Enable & Generate Config

配置方式（按优先级）/ Configuration (in priority order):
  1. 环境变量 / Environment variable (recommended for CI & agents):
       export MIAOSHOU_MCP_KEY="mcp_your_key_here"
       # 可选 / Optional:
       export MIAOSHOU_MCP_URL="https://j.erp.91miaoshou.com/mcp"

  2. 指定配置文件 / Explicit config file:
       python3 scripts/miaoshou_cli.py --config /path/to/miaoshou-mcp.json ping

  3. 默认本机配置文件 / Default local config file:
       ~/.local/share/miaoshou-ops/miaoshou-mcp.json  (chmod 600)
       {
         "url": "https://j.erp.91miaoshou.com/mcp",
         "header": "X-Mcp-Key",
         "api_key": "mcp_your_key_here"
       }
"""


class MiaoshouError(Exception):
    """Base exception for Miaoshou CLI errors."""


class ConfigError(MiaoshouError):
    """Raised when credentials or configuration cannot be loaded."""


class WriteGuardError(MiaoshouError):
    """Raised when a write-classified tool is invoked without --confirm-write."""

    def __init__(self, tool_name: str, reason: str, sanitized_params: Dict[str, Any]) -> None:
        self.tool_name = tool_name
        self.reason = reason
        self.sanitized_params = sanitized_params
        super().__init__(f"Write operation blocked by safety guardrail: {tool_name} ({reason})")


class McpProtocolError(MiaoshouError):
    """Raised on HTTP, JSON-RPC, or SSE protocol failures."""


class McpToolError(MiaoshouError):
    """Raised when an MCP tool returns isError=true or business error payload."""


@dataclass(frozen=True)
class MiaoshouConfig:
    url: str
    header: str
    api_key: str
    source: str

    def redacted_dict(self) -> Dict[str, str]:
        return {
            "url": self.url,
            "header": self.header,
            "api_key": "***REDACTED***" if self.api_key else "",
            "source": self.source,
        }


def redact_secrets(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Scrub API keys, X-Mcp-Key headers, and tokens from any string."""
    if not text:
        return text
    out = str(text)
    for secret in extra_secrets:
        if secret and len(secret) >= 4:
            out = out.replace(secret, "***REDACTED***")
    # Scrub Miaoshou mcp_ keys (long API tokens; exact loaded secrets are already scrubbed above)
    out = re.sub(r"\bmcp_[A-Za-z0-9_\-]{12,}\b", "***REDACTED***", out)
    # Scrub X-Mcp-Key header values
    out = re.sub(
        r"(?i)(X-Mcp-Key\s*[:=]\s*[\"']?)([^\"'\s,;}\]]+)",
        r"\1***REDACTED***",
        out,
    )
    # Scrub Authorization Bearer values
    out = re.sub(
        r"(?i)(Authorization\s*[:=]\s*Bearer\s+)([^\s,;\"'}\]]+)",
        r"\1***REDACTED***",
        out,
    )
    # Scrub api_key fields in JSON/text
    out = re.sub(
        r"(?i)([\"']?api_key[\"']?\s*[:=]\s*[\"'])([^\"']+)([\"'])",
        r"\1***REDACTED***\3",
        out,
    )
    return out


def sanitize_value(value: Any, extra_secrets: Iterable[str] = ()) -> Any:
    """Recursively redact sensitive keys and secret patterns in structured data."""
    if isinstance(value, dict):
        sanitized: Dict[str, Any] = {}
        for k, v in value.items():
            if str(k).lower() in SENSITIVE_PARAM_KEYS:
                sanitized[k] = "***REDACTED***"
            else:
                sanitized[k] = sanitize_value(v, extra_secrets)
        return sanitized
    if isinstance(value, list):
        return [sanitize_value(item, extra_secrets) for item in value]
    if isinstance(value, str):
        return redact_secrets(value, extra_secrets)
    return value


def tokenize_tool_name(tool_name: str) -> List[str]:
    """Split camelCase / PascalCase / snake_case / kebab-case into lowercase tokens."""
    if not tool_name:
        return []
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", tool_name)
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)
    spaced = re.sub(r"[^A-Za-z0-9]+", " ", spaced)
    return [tok.lower() for tok in spaced.split() if tok]


def classify_tool_access(tool_name: str) -> Tuple[bool, str]:
    """Classify whether a tool is a write/mutating operation.

    Returns:
        (is_write, reason)
        Conservative fail-safe design: unknown tools without a clear read-only
        verb default to write-guarded.
    """
    if not tool_name or not tool_name.strip():
        return True, "empty tool name"

    name = tool_name.strip()
    if name in KNOWN_READONLY_TOOLS:
        return False, "verified read-only tool"

    lower_compact = re.sub(r"[^a-z0-9]", "", name.lower())
    for sub in FORCE_WRITE_SUBSTRINGS:
        if sub in lower_compact:
            return True, f"matched write pattern '{sub}'"

    tokens = tokenize_tool_name(name)
    matched_write = sorted(set(tokens) & FORCE_WRITE_TOKENS)
    if matched_write:
        return True, f"matched write keyword(s): {', '.join(matched_write)}"

    # Special handling for standalone "order" when not part of a known read-only prefix/noun
    # e.g. "orderSomething" without a clear read verb will already be caught below.
    has_read_verb = bool(set(tokens) & READ_VERB_TOKENS)
    if not has_read_verb:
        return True, "unclassified tool without explicit read-only verb (fail-safe)"

    return False, "inferred read-only tool"


def load_config(
    config_path: Optional[str] = None,
    url_override: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    default_config_path: Optional[Path] = None,
) -> MiaoshouConfig:
    """Load Miaoshou MCP credentials strictly following priority:
    1. MIAOSHOU_MCP_KEY env var (+ optional MIAOSHOU_MCP_URL / MIAOSHOU_MCP_HEADER)
    2. --config <path>
    3. ~/.local/share/miaoshou-ops/miaoshou-mcp.json
    """
    environ = env if env is not None else os.environ
    fallback_path = default_config_path if default_config_path is not None else DEFAULT_CONFIG_PATH

    env_key = (environ.get("MIAOSHOU_MCP_KEY") or "").strip()
    if env_key:
        url = (url_override or environ.get("MIAOSHOU_MCP_URL") or DEFAULT_MCP_URL).strip()
        header = (environ.get("MIAOSHOU_MCP_HEADER") or DEFAULT_MCP_HEADER).strip()
        return MiaoshouConfig(url=url, header=header, api_key=env_key, source="env:MIAOSHOU_MCP_KEY")

    candidate_paths: List[Tuple[Path, str, bool]] = []
    if config_path:
        candidate_paths.append((Path(config_path).expanduser(), f"config:{config_path}", True))
    else:
        candidate_paths.append((fallback_path.expanduser(), f"default:{fallback_path}", False))

    for path, source, required in candidate_paths:
        if not path.exists():
            if required:
                raise ConfigError(f"指定的配置文件不存在 / Config file not found: {path}\n\n{CONFIG_GUIDE}")
            continue
        try:
            raw_text = path.read_text(encoding="utf-8")
            data = json.loads(raw_text)
        except Exception as exc:
            raise ConfigError(
                f"无法解析配置文件 / Failed to parse config JSON ({path}): {redact_secrets(str(exc))}\n\n{CONFIG_GUIDE}"
            ) from exc

        if not isinstance(data, dict):
            raise ConfigError(f"配置文件必须是 JSON 对象 / Config must be a JSON object: {path}\n\n{CONFIG_GUIDE}")

        api_key = str(data.get("api_key") or "").strip()
        if not api_key:
            raise ConfigError(f"配置文件缺少 api_key 字段 / Missing 'api_key' in config: {path}\n\n{CONFIG_GUIDE}")

        url = str(url_override or data.get("url") or environ.get("MIAOSHOU_MCP_URL") or DEFAULT_MCP_URL).strip()
        header = str(data.get("header") or environ.get("MIAOSHOU_MCP_HEADER") or DEFAULT_MCP_HEADER).strip()
        return MiaoshouConfig(url=url, header=header, api_key=api_key, source=source)

    raise ConfigError(CONFIG_GUIDE)


def parse_sse_messages(raw_text: str) -> List[Dict[str, Any]]:
    """Parse text/event-stream (SSE) payload into a list of JSON objects."""
    messages: List[Dict[str, Any]] = []
    data_lines: List[str] = []

    def flush() -> None:
        if not data_lines:
            return
        payload = "\n".join(data_lines).strip()
        data_lines.clear()
        if not payload or payload == "[DONE]":
            return
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise McpProtocolError(
                f"Invalid JSON inside SSE event: {redact_secrets(str(exc))}"
            ) from exc
        if isinstance(parsed, dict):
            messages.append(parsed)
        elif isinstance(parsed, list):
            messages.extend(item for item in parsed if isinstance(item, dict))

    for raw_line in raw_text.splitlines():
        line = raw_line.rstrip("\r")
        if line == "":
            flush()
            continue
        if line.startswith(":"):
            continue
        if line.startswith("data:"):
            val = line[5:]
            if val.startswith(" "):
                val = val[1:]
            data_lines.append(val)
    flush()
    return messages


def parse_jsonrpc_response(
    raw_bytes: bytes,
    content_type: str,
    request_id: Optional[int],
    extra_secrets: Iterable[str] = (),
) -> Optional[Dict[str, Any]]:
    """Decode an HTTP response body (application/json or text/event-stream)."""
    raw_text = raw_bytes.decode("utf-8", errors="replace").strip()
    if not raw_text:
        return None

    ct_lower = (content_type or "").lower()
    is_sse = "text/event-stream" in ct_lower or raw_text.startswith("event:") or raw_text.startswith("data:")

    if is_sse:
        messages = parse_sse_messages(raw_text)
        if not messages:
            return None
        if request_id is not None:
            for msg in messages:
                if msg.get("id") == request_id:
                    return msg
        # Fallback: prefer message carrying result/error
        for msg in reversed(messages):
            if "result" in msg or "error" in msg:
                return msg
        return messages[-1]

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        snippet = redact_secrets(raw_text[:300], extra_secrets)
        raise McpProtocolError(
            f"Expected JSON or SSE response (Content-Type={content_type!r}), got invalid body: {snippet}"
        ) from exc

    if isinstance(parsed, list):
        if request_id is not None:
            for item in parsed:
                if isinstance(item, dict) and item.get("id") == request_id:
                    return item
        for item in reversed(parsed):
            if isinstance(item, dict):
                return item
        return None

    if isinstance(parsed, dict):
        return parsed

    raise McpProtocolError(f"Unexpected JSON-RPC payload type: {type(parsed).__name__}")


def unwrap_mcp_tool_result(result: Any, extra_secrets: Iterable[str] = ()) -> Any:
    """Extract structured JSON or plain text from an MCP tools/call result."""
    if not isinstance(result, dict):
        return result

    is_error = bool(result.get("isError"))
    structured = result.get("structuredContent")
    content = result.get("content")

    text_parts: List[str] = []
    if isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                text_parts.append(block["text"])
            elif isinstance(block, dict):
                text_parts.append(json.dumps(block, ensure_ascii=False))

    combined_text = "\n".join(text_parts).strip()

    if is_error:
        detail = combined_text or json.dumps(result, ensure_ascii=False)
        raise McpToolError(redact_secrets(detail, extra_secrets))

    if structured is not None:
        return structured

    if combined_text:
        try:
            parsed = json.loads(combined_text)
            return parsed
        except json.JSONDecodeError:
            return combined_text

    return result


class MiaoshouMCPClient:
    """Streamable HTTP JSON-RPC 2.0 client for Miaoshou ERP MCP gateway."""

    def __init__(
        self,
        config: MiaoshouConfig,
        timeout: float = DEFAULT_TIMEOUT,
        opener: Optional[Any] = None,
    ) -> None:
        self.config = config
        self.timeout = timeout
        self._opener = opener
        self._session_id: Optional[str] = None
        self._initialized: bool = False
        self._req_id: int = 0

    @property
    def session_id(self) -> Optional[str]:
        return self._session_id

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def _build_headers(self) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": f"{CLIENT_NAME}/{CLIENT_VERSION}",
            self.config.header: self.config.api_key,
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        return headers

    def _post_jsonrpc(self, payload: Dict[str, Any], expect_response: bool = True) -> Optional[Dict[str, Any]]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            self.config.url,
            data=body,
            headers=self._build_headers(),
            method="POST",
        )
        secrets = (self.config.api_key,)

        try:
            if self._opener is not None:
                resp_cm = self._opener(req, timeout=self.timeout)
            else:
                resp_cm = urllib.request.urlopen(req, timeout=self.timeout)
            with resp_cm as resp:
                status = getattr(resp, "status", 200)
                headers = resp.headers
                if headers is not None:
                    sid = headers.get("Mcp-Session-Id") or headers.get("mcp-session-id")
                    if sid:
                        self._session_id = sid.strip()
                content_type = headers.get("Content-Type", "") if headers is not None else ""
                raw_bytes = resp.read()
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")
            except Exception:
                err_body = ""
            safe_body = redact_secrets(err_body[:500], secrets)
            safe_reason = redact_secrets(str(exc.reason), secrets)
            hint = ""
            if exc.code in (401, 403):
                hint = " (请检查 X-Mcp-Key 是否有效或已在妙手后台开启 MCP / Verify X-Mcp-Key)"
            raise McpProtocolError(
                f"HTTP {exc.code} {safe_reason}{hint}" + (f": {safe_body}" if safe_body else "")
            ) from None
        except urllib.error.URLError as exc:
            safe_reason = redact_secrets(str(exc.reason), secrets)
            raise McpProtocolError(f"Network error connecting to Miaoshou MCP: {safe_reason}") from None
        except TimeoutError:
            raise McpProtocolError(f"Request timed out after {self.timeout}s") from None
        except Exception as exc:
            raise McpProtocolError(f"Unexpected transport error: {redact_secrets(str(exc), secrets)}") from None

        if not expect_response and status in (200, 202, 204):
            return None

        msg = parse_jsonrpc_response(
            raw_bytes=raw_bytes,
            content_type=content_type,
            request_id=payload.get("id"),
            extra_secrets=secrets,
        )
        if msg is None:
            if expect_response:
                raise McpProtocolError("Empty response from Miaoshou MCP gateway")
            return None

        if "error" in msg and msg["error"] is not None:
            err = msg["error"]
            if isinstance(err, dict):
                code = err.get("code", "unknown")
                message = redact_secrets(str(err.get("message", "Unknown JSON-RPC error")), secrets)
                data = err.get("data")
                extra = f" | data={redact_secrets(json.dumps(data, ensure_ascii=False), secrets)}" if data else ""
                raise McpProtocolError(f"JSON-RPC error [{code}]: {message}{extra}")
            raise McpProtocolError(f"JSON-RPC error: {redact_secrets(str(err), secrets)}")

        return msg

    def initialize(self) -> Dict[str, Any]:
        """Perform MCP Streamable HTTP initialize handshake."""
        req_id = self._next_id()
        payload = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "initialize",
            "params": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": CLIENT_NAME, "version": CLIENT_VERSION},
            },
        }
        msg = self._post_jsonrpc(payload, expect_response=True)
        self._initialized = True
        # Best-effort initialized notification (per MCP Streamable HTTP spec)
        try:
            self._post_jsonrpc(
                {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
                expect_response=False,
            )
        except McpProtocolError:
            pass
        return (msg or {}).get("result", {})

    def ensure_initialized(self) -> None:
        if not self._initialized:
            self.initialize()

    def call_mcp_tool(self, mcp_tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> Any:
        """Invoke a top-level MCP tool via tools/call."""
        self.ensure_initialized()
        req_id = self._next_id()
        payload = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {
                "name": mcp_tool_name,
                "arguments": arguments if arguments is not None else {},
            },
        }
        msg = self._post_jsonrpc(payload, expect_response=True)
        result = (msg or {}).get("result")
        return unwrap_mcp_tool_result(result, extra_secrets=(self.config.api_key,))

    def invoke_business_tool(self, tool_name: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Invoke either a top-level meta tool directly or a business tool via callTool."""
        clean_params = params if params is not None else {}
        if tool_name in TOP_LEVEL_META_TOOLS:
            return self.call_mcp_tool(tool_name, clean_params)
        return self.call_mcp_tool(
            "callTool",
            {
                "toolName": tool_name,
                "params": clean_params,
            },
        )


def build_jsonrpc_preview(
    tool_name: str,
    params: Dict[str, Any],
    url: str = DEFAULT_MCP_URL,
    header: str = DEFAULT_MCP_HEADER,
    extra_secrets: Iterable[str] = (),
) -> Dict[str, Any]:
    """Construct a sanitized dry-run preview of the outbound JSON-RPC request."""
    safe_params = sanitize_value(params, extra_secrets)
    if tool_name in TOP_LEVEL_META_TOOLS:
        mcp_name = tool_name
        mcp_args = safe_params
    else:
        mcp_name = "callTool"
        mcp_args = {"toolName": tool_name, "params": safe_params}

    effective_tool = tool_name
    if tool_name == "callTool" and isinstance(params.get("toolName"), str):
        effective_tool = params["toolName"]
    is_write, reason = classify_tool_access(effective_tool)

    return {
        "dry_run": True,
        "endpoint": url,
        "headers": {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            header: "***REDACTED***",
        },
        "target_tool": effective_tool,
        "access_classification": "write-guarded" if is_write else "read-only",
        "classification_reason": reason,
        "jsonrpc_request": {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": mcp_name,
                "arguments": mcp_args,
            },
        },
    }


def enforce_write_guard(
    tool_name: str,
    params: Dict[str, Any],
    confirm_write: bool,
    extra_secrets: Iterable[str] = (),
) -> None:
    """Block write-classified tools unless confirm_write=True.

    Also inspects params['toolName'] when tool_name == 'callTool' to prevent
    bypassing the guardrail via nested meta-tool invocation.
    """
    effective_tool = tool_name
    effective_params = params
    if tool_name == "callTool" and isinstance(params.get("toolName"), str):
        effective_tool = params["toolName"]
        if isinstance(params.get("params"), dict):
            effective_params = params["params"]

    is_write, reason = classify_tool_access(effective_tool)
    if is_write and not confirm_write:
        raise WriteGuardError(
            tool_name=effective_tool,
            reason=reason,
            sanitized_params=sanitize_value(effective_params, extra_secrets),
        )


def parse_int_list(raw: Optional[str], flag_name: str) -> Optional[List[int]]:
    if raw is None or not raw.strip():
        return None
    out: List[int] = []
    for part in raw.split(","):
        token = part.strip()
        if not token:
            continue
        try:
            out.append(int(token))
        except ValueError as exc:
            raise MiaoshouError(f"Invalid integer '{token}' in {flag_name}") from exc
    if not out:
        raise MiaoshouError(f"{flag_name} must contain at least one integer ID")
    return out


def parse_str_list(raw: Optional[str]) -> Optional[List[str]]:
    if raw is None or not raw.strip():
        return None
    items = [p.strip() for p in raw.split(",") if p.strip()]
    return items or None


def validate_range(value: int, min_val: int, max_val: int, name: str) -> int:
    if value < min_val or value > max_val:
        raise MiaoshouError(f"{name} must be between {min_val} and {max_val} (got {value})")
    return value


def extract_records(data: Any) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    """Best-effort extraction of (list_of_records, total_count) from Miaoshou responses."""
    if isinstance(data, list):
        dicts = [x for x in data if isinstance(x, dict)]
        return dicts, len(data)
    if not isinstance(data, dict):
        return [], None

    # Unwrap common Miaoshou envelopes: {result, data, list, rows, records, ...}
    candidates = [data]
    for key in ("data", "result", "body", "pageData"):
        nested = data.get(key)
        if isinstance(nested, dict):
            candidates.append(nested)
        elif isinstance(nested, list):
            dicts = [x for x in nested if isinstance(x, dict)]
            total = data.get("total") or data.get("totalCount") or data.get("count")
            return dicts, int(total) if isinstance(total, (int, float)) else len(nested)

    list_keys = (
        "list",
        "rows",
        "records",
        "items",
        "shopList",
        "orderPackageList",
        "packageList",
        "resellerAccountList",
        "accountList",
        "warehouseList",
        "providerAuthList",
        "platformWarehouseList",
        "purchaseRecordList",
        "goodsPurchaseOrderList",
        "detailList",
        "dataList",
        "orderList",
        "saleList",
        "groups",
        "tools",
    )
    total_keys = ("total", "totalCount", "totalNum", "count", "totalSize")

    for obj in candidates:
        total_val: Optional[int] = None
        for tk in total_keys:
            if isinstance(obj.get(tk), (int, float)):
                total_val = int(obj[tk])
                break
        for lk in list_keys:
            val = obj.get(lk)
            if isinstance(val, list):
                dicts = [x for x in val if isinstance(x, dict)]
                return dicts, total_val if total_val is not None else len(val)
        # Fallback: pick first *List / list-of-dicts field in the response object
        for k, val in obj.items():
            if isinstance(val, list) and (k.endswith("List") or (val and isinstance(val[0], dict))):
                dicts = [x for x in val if isinstance(x, dict)]
                return dicts, total_val if total_val is not None else len(val)
    return [], None


def truncate(val: Any, max_len: int = 48) -> str:
    s = "" if val is None else str(val).replace("\n", " ").strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 3] + "..."


def format_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    str_rows = [[str(c) for c in r] for r in rows]
    widths = [len(h) for h in headers]
    for r in str_rows:
        for i, cell in enumerate(r):
            if i < len(widths):
                widths[i] = max(widths[i], len(cell))
    lines = [
        "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers)),
        "  ".join("-" * widths[i] for i in range(len(headers))),
    ]
    for r in str_rows:
        lines.append("  ".join(r[i].ljust(widths[i]) if i < len(r) else "" for i in range(len(headers))))
    return "\n".join(lines)


def pick_first(d: Dict[str, Any], *keys: str, default: str = "-") -> Any:
    for k in keys:
        if k in d and d[k] is not None and d[k] != "":
            return d[k]
    return default


def format_readable(command: str, data: Any, meta: Optional[Dict[str, Any]] = None) -> str:
    """Render concise human-readable summaries for CLI commands."""
    meta = meta or {}

    if command == "ping":
        return f"OK: Miaoshou MCP gateway reachable (echo -> {data})"

    if command == "groups":
        groups = data if isinstance(data, list) else extract_records(data)[0]
        if not groups:
            return "No matching tool groups found."
        rows = [(g.get("name", "-"), g.get("description", "-")) for g in groups if isinstance(g, dict)]
        header = f"Found {len(rows)} tool group(s):"
        return f"{header}\n{format_table(['Group', 'Description'], rows)}"

    if command == "tools":
        tools = data if isinstance(data, list) else extract_records(data)[0]
        group_name = meta.get("group", "")
        if not tools:
            return f"No tools found in group '{group_name}'."
        lines = [f"Group '{group_name}' — {len(tools)} tool(s):"]
        for t in tools:
            if not isinstance(t, dict):
                continue
            name = str(t.get("name", "-"))
            desc = str(t.get("description", "-"))
            is_write, _ = classify_tool_access(name)
            tag = "WRITE" if is_write else "READ"
            schema = t.get("inputSchema") or {}
            req = schema.get("required") or []
            props = schema.get("properties") or {}
            req_str = ", ".join(req) if req else "(none)"
            opt_keys = [k for k in props.keys() if k not in req]
            opt_str = ", ".join(opt_keys[:8]) + (" ..." if len(opt_keys) > 8 else "")
            lines.append(f"\n  [{tag}] {name}")
            lines.append(f"    Desc    : {desc}")
            lines.append(f"    Required: {req_str}")
            if opt_str:
                lines.append(f"    Optional: {opt_str}")
            if meta.get("full_schema") and props:
                for pk, pv in props.items():
                    ptype = pv.get("type", "any") if isinstance(pv, dict) else "any"
                    pdesc = truncate(pv.get("description", ""), 72) if isinstance(pv, dict) else ""
                    star = "*" if pk in req else ""
                    lines.append(f"      - {pk}{star} ({ptype}): {pdesc}")
        return "\n".join(lines)

    if command == "shops":
        records, total = extract_records(data)
        if not records:
            return f"No shops found (total={total if total is not None else 0})."
        rows = []
        for s in records:
            rows.append(
                [
                    pick_first(s, "shopId", "id"),
                    truncate(pick_first(s, "shopNick", "shopName", "name", "aliasName"), 32),
                    pick_first(s, "platform", "platformCode"),
                    pick_first(s, "site", "siteCode", "country"),
                    pick_first(s, "status", "authStatus", "state"),
                ]
            )
        hdr = f"Shops: showing {len(rows)}" + (f" / total {total}" if total is not None else "")
        return f"{hdr}\n{format_table(['ShopID', 'Name', 'Platform', 'Site', 'Status'], rows)}"

    if command in ("packages", "orders"):
        if meta.get("detail"):
            return json.dumps(data, ensure_ascii=False, indent=2)
        records, total = extract_records(data)
        if not records:
            return f"No packages found (total={total if total is not None else 0})."
        rows = []
        for p in records:
            order_info = p.get("orderInfo") if isinstance(p.get("orderInfo"), dict) else {}
            order_sn = pick_first(p, "platformOrderSn", "orderSn", "platformOrderSns", default="")
            if not order_sn:
                order_sn = pick_first(order_info, "platformOrderSn", "orderSn")
            created = pick_first(p, "gmtCreate", "gmtOrderStart", "createTime", default="")
            if not created:
                created = pick_first(order_info, "gmtOrderStart", "gmtCreate")
            rows.append(
                [
                    pick_first(p, "opOrderPackageId", "packageId", "id"),
                    truncate(order_sn, 28),
                    pick_first(p, "platform", "platformCode"),
                    pick_first(p, "shopId"),
                    truncate(pick_first(p, "appPackageStatusText", "appPackageStatus", "packageStatus", "status"), 24),
                    truncate(created, 19),
                ]
            )
        hdr = f"Packages: showing {len(rows)}" + (f" / total {total}" if total is not None else "")
        return f"{hdr}\n{format_table(['PackageID', 'OrderSN', 'Platform', 'ShopID', 'Status', 'Created'], rows)}"

    if command == "resell-accounts":
        records, total = extract_records(data)
        if not records:
            return f"No resell accounts/addresses found (total={total if total is not None else 0})."
        if meta.get("addresses"):
            rows = [
                [
                    pick_first(a, "addressId", "id"),
                    truncate(pick_first(a, "contactName", "receiverName", "name"), 20),
                    truncate(pick_first(a, "fullAddress", "address", "detailAddress"), 48),
                ]
                for a in records
            ]
            return f"Addresses ({len(rows)}):\n{format_table(['ID', 'Contact', 'Address'], rows)}"
        rows = [
            [
                pick_first(a, "resellerAccountId", "id", "accountId"),
                pick_first(a, "platform", "purchasePlatform", "type"),
                truncate(pick_first(a, "resellerNick", "resellerAccount", "accountName", "nickName", "loginId", "name"), 30),
                pick_first(a, "authStatus", "status", "isValid"),
            ]
            for a in records
        ]
        hdr = f"Resell Accounts: showing {len(rows)}" + (f" / total {total}" if total is not None else "")
        return f"{hdr}\n{format_table(['AccountID', 'Platform', 'Name', 'Status'], rows)}"

    if command == "purchase-records":
        if meta.get("detail"):
            return json.dumps(data, ensure_ascii=False, indent=2)
        records, total = extract_records(data)
        if not records:
            return f"No purchase records found (total={total if total is not None else 0})."
        rows = [
            [
                truncate(pick_first(r, "purchaseOrderSn", "goodsPurchaseOrderId", "id"), 24),
                pick_first(r, "purchasePlatform", "source"),
                truncate(pick_first(r, "purchaseOrderStatus", "status", "tab"), 20),
                truncate(pick_first(r, "waybillCode", "trackingNo"), 24),
                truncate(pick_first(r, "platformOrderSn", "appPackageNo"), 24),
            ]
            for r in records
        ]
        hdr = f"Purchase Records: showing {len(rows)}" + (f" / total {total}" if total is not None else "")
        return f"{hdr}\n{format_table(['PurchaseSN', 'Platform', 'Status', 'Waybill', 'Order/Pkg'], rows)}"

    if command == "warehouses":
        records, total = extract_records(data)
        if not records:
            return f"No warehouses found (total={total if total is not None else 0})."
        rows = [
            [
                pick_first(w, "warehouseId", "thirdWarehouseProviderAuthId", "id"),
                truncate(pick_first(w, "warehouseName", "providerName", "authName", "name"), 36),
                pick_first(w, "warehouseType", "providerCode", "platformWarehouseType", "type", default="self"),
                pick_first(w, "status", "authStatus", "isEnable", "isDefault"),
            ]
            for w in records
        ]
        hdr = f"Warehouses: showing {len(rows)}" + (f" / total {total}" if total is not None else "")
        return f"{hdr}\n{format_table(['ID', 'Name', 'Type', 'Status'], rows)}"

    if command in ("ozon-profit", "sales", "collect-box"):
        records, total = extract_records(data)
        if records:
            hdr = f"{command}: showing {len(records)}" + (f" / total {total}" if total is not None else "")
            preview = json.dumps(records[:10], ensure_ascii=False, indent=2)
            more = f"\n... ({len(records) - 10} more records; pass --json for full output)" if len(records) > 10 else ""
            return f"{hdr}\n{preview}{more}"

    if isinstance(data, (dict, list)):
        return json.dumps(data, ensure_ascii=False, indent=2)
    return str(data)


def execute_tool_request(
    tool_name: str,
    params: Dict[str, Any],
    args: argparse.Namespace,
    command_label: str,
    meta: Optional[Dict[str, Any]] = None,
    post_process: Optional[Any] = None,
) -> Any:
    """Unified execution path: write-guard -> dry-run -> load config -> RPC call."""
    confirm_write = bool(getattr(args, "confirm_write", False))
    dry_run = bool(getattr(args, "dry_run", False))

    if dry_run:
        url = getattr(args, "url", None) or os.environ.get("MIAOSHOU_MCP_URL") or DEFAULT_MCP_URL
        header = os.environ.get("MIAOSHOU_MCP_HEADER") or DEFAULT_MCP_HEADER
        preview = build_jsonrpc_preview(tool_name, params, url=url, header=header)
        print(json.dumps(preview, ensure_ascii=False, indent=2))
        return preview

    enforce_write_guard(tool_name, params, confirm_write=confirm_write)

    config = load_config(
        config_path=getattr(args, "config", None),
        url_override=getattr(args, "url", None),
    )
    client = MiaoshouMCPClient(config=config, timeout=float(getattr(args, "timeout", DEFAULT_TIMEOUT)))
    result = client.invoke_business_tool(tool_name, params)
    if post_process is not None:
        result = post_process(result)

    if getattr(args, "json_output", False):
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_readable(command_label, result, meta=meta))
    return result


# ---------------------------------------------------------------------------
# Subcommand handlers
# ---------------------------------------------------------------------------


def cmd_ping(args: argparse.Namespace) -> None:
    execute_tool_request("echo", {}, args, command_label="ping")


def cmd_shops(args: argparse.Namespace) -> None:
    page = validate_range(args.page, 1, 100000, "--page")
    page_size = validate_range(args.page_size, 1, 100, "--page-size")
    params: Dict[str, Any] = {
        "platform": args.platform,
        "pageNo": page,
        "pageSize": page_size,
    }
    if args.site:
        params["site"] = args.site
    execute_tool_request("productShopGetShopList", params, args, command_label="shops")


def cmd_groups(args: argparse.Namespace) -> None:
    query = (args.query or "").strip().lower()

    def filter_groups(data: Any) -> Any:
        if not query:
            return data
        items = data if isinstance(data, list) else extract_records(data)[0]
        filtered = [
            g
            for g in items
            if isinstance(g, dict)
            and (
                query in str(g.get("name", "")).lower()
                or query in str(g.get("description", "")).lower()
            )
        ]
        return filtered

    execute_tool_request("getToolGroupList", {}, args, command_label="groups", post_process=filter_groups)


def cmd_tools(args: argparse.Namespace) -> None:
    query = (args.query or "").strip().lower()

    def filter_tools(data: Any) -> Any:
        if not query:
            return data
        items = data if isinstance(data, list) else extract_records(data)[0]
        return [
            t
            for t in items
            if isinstance(t, dict)
            and (
                query in str(t.get("name", "")).lower()
                or query in str(t.get("description", "")).lower()
            )
        ]

    execute_tool_request(
        "getToolListByGroup",
        {"groupName": args.group},
        args,
        command_label="tools",
        meta={"group": args.group, "full_schema": bool(args.full_schema)},
        post_process=filter_tools,
    )


def cmd_call(args: argparse.Namespace) -> None:
    params: Dict[str, Any] = {}
    if args.params and args.params_file:
        raise MiaoshouError("Cannot specify both --params and --params-file")
    if args.params:
        try:
            parsed = json.loads(args.params)
        except json.JSONDecodeError as exc:
            raise MiaoshouError(f"Invalid JSON in --params: {exc}") from exc
        if not isinstance(parsed, dict):
            raise MiaoshouError("--params must be a JSON object")
        params = parsed
    elif args.params_file:
        p = Path(args.params_file).expanduser()
        if not p.exists():
            raise MiaoshouError(f"Params file not found: {p}")
        try:
            parsed = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise MiaoshouError(f"Invalid JSON in --params-file ({p}): {exc}") from exc
        if not isinstance(parsed, dict):
            raise MiaoshouError("--params-file must contain a JSON object")
        params = parsed

    execute_tool_request(args.tool_name, params, args, command_label="call")


def cmd_packages(args: argparse.Namespace) -> None:
    if args.package_id is not None:
        validate_range(args.package_id, 1, 10**18, "--package-id")
        execute_tool_request(
            "orderPackageFetchGetPackageInfo",
            {"opOrderPackageId": args.package_id},
            args,
            command_label="packages",
            meta={"detail": True},
        )
        return

    page = validate_range(args.page, 1, 100000, "--page")
    page_size = validate_range(args.page_size, 10, 200, "--page-size")
    params: Dict[str, Any] = {"page": page, "pageSize": page_size}
    if args.platform:
        params["platform"] = args.platform
    shop_ids = parse_int_list(args.shop_ids, "--shop-ids")
    if shop_ids:
        params["shopIds"] = shop_ids
    if args.status:
        params["appPackageStatus"] = args.status
    if args.tab:
        params["appPackageTab"] = args.tab
    if args.order_sns:
        params["platformOrderSns"] = args.order_sns
    if args.create_from:
        params["gmtCreateFrom"] = args.create_from
    if args.create_to:
        params["gmtCreateTo"] = args.create_to
    if args.modified_from:
        params["gmtModifiedFrom"] = args.modified_from
    if args.modified_to:
        params["gmtModifiedTo"] = args.modified_to

    execute_tool_request("orderPackageFetchSearchPackageList", params, args, command_label="packages")


def cmd_resell_accounts(args: argparse.Namespace) -> None:
    if args.account_id is not None:
        execute_tool_request(
            "resellAccountFetchGetResellerAccountAddressList",
            {"resellerAccountId": args.account_id},
            args,
            command_label="resell-accounts",
            meta={"addresses": True},
        )
        return

    page = validate_range(args.page, 1, 100000, "--page")
    page_size = validate_range(args.page_size, 10, 100, "--page-size")
    execute_tool_request(
        "resellAccountFetchSearchResellerAccountPage",
        {"page": page, "pageSize": page_size},
        args,
        command_label="resell-accounts",
    )


def cmd_purchase_records(args: argparse.Namespace) -> None:
    if args.detail or args.purchase_sn or args.waybill_code:
        params: Dict[str, Any] = {}
        if args.purchase_sn:
            params["purchaseOrderSn"] = args.purchase_sn
        if args.waybill_code:
            params["waybillCode"] = args.waybill_code
        if not params:
            raise MiaoshouError("--detail requires --purchase-sn and/or --waybill-code")
        execute_tool_request(
            "orderPurchaseOrderPurchaseRecordGetDetail",
            params,
            args,
            command_label="purchase-records",
            meta={"detail": True},
        )
        return

    if args.source == "purchase-orders":
        page = validate_range(args.page, 1, 100000, "--page")
        page_size = validate_range(args.page_size, 10, 100, "--page-size")
        execute_tool_request(
            "ewmGoodsPurchaseOrderFetchSearchGoodsPurchaseOrderPage",
            {"page": page, "pageSize": page_size},
            args,
            command_label="purchase-records",
        )
        return

    page = validate_range(args.page, 1, 100000, "--page")
    page_size = validate_range(args.page_size, 10, 500, "--page-size")
    params = {"page": page, "pageSize": page_size}
    shop_ids = parse_int_list(args.shop_ids, "--shop-ids")
    if shop_ids:
        params["shopIds"] = shop_ids
    if args.purchase_platform:
        params["purchasePlatform"] = args.purchase_platform
    if args.status:
        params["purchaseOrderStatus"] = args.status
    if args.seller:
        params["purchaseOrderSeller"] = args.seller
    if args.sn_type:
        params["snType"] = args.sn_type
    if args.sn_value:
        params["snValue"] = args.sn_value
    if args.gmt_range_type:
        params["gmtRangeType"] = args.gmt_range_type
    if args.date_from:
        params["gmtRangeFrom"] = args.date_from
    if args.date_to:
        params["gmtRangeTo"] = args.date_to
    if args.forwarder_id is not None:
        params["forwarderId"] = args.forwarder_id
    if args.abnormal_only:
        params["isFilterAbnormal"] = 1

    execute_tool_request(
        "orderPurchaseOrderPurchaseRecordSearchList",
        params,
        args,
        command_label="purchase-records",
    )


def cmd_warehouses(args: argparse.Namespace) -> None:
    wh_type = args.type
    if wh_type == "supplier":
        execute_tool_request("ewmWarehouseFetchSupplierWarehouseList", {}, args, command_label="warehouses")
        return

    page = validate_range(args.page, 1, 100000, "--page")
    page_size = validate_range(args.page_size, 10, 100, "--page-size")

    if wh_type == "self":
        execute_tool_request(
            "ewmWarehouseFetchSearchWarehousePage",
            {"page": page, "pageSize": page_size},
            args,
            command_label="warehouses",
        )
    elif wh_type == "third-auth":
        execute_tool_request(
            "ewmThirdWarehouseFetchSearchThirdProviderAuthPage",
            {"page": page, "pageSize": page_size},
            args,
            command_label="warehouses",
        )
    elif wh_type == "platform":
        execute_tool_request(
            "ewmThirdWarehouseFetchSearchPlatformWarehousePage",
            {
                "page": page,
                "pageSize": page_size,
                "platformWarehouseType": args.platform_type,
            },
            args,
            command_label="warehouses",
        )


def cmd_ozon_profit(args: argparse.Namespace) -> None:
    shop_ids = parse_int_list(args.shop_ids, "--shop-ids")
    if not shop_ids:
        raise MiaoshouError("--shop-ids is required")
    page = validate_range(args.page, 1, 100000, "--page")
    page_size = validate_range(args.page_size, 1, 500, "--page-size")

    params: Dict[str, Any] = {
        "platform": args.platform,
        "shopIds": shop_ids,
        "orderGmtType": args.gmt_type,
        "gmtStartFrom": args.date_from,
        "gmtStartTo": args.date_to,
        "page": page,
        "pageSize": page_size,
    }
    statuses = parse_str_list(args.status)
    if statuses:
        params["appOrderStatus"] = statuses
    if args.order_sns:
        params["platformOrderSns"] = args.order_sns
    if args.tracking_nos:
        params["trackingNos"] = args.tracking_nos
    if args.settle_status is not None:
        params["settleStatus"] = args.settle_status
    if args.sort_field:
        params["sortField"] = args.sort_field
    if args.sort_type:
        params["sortType"] = args.sort_type

    tool = (
        "orderDataProfitSearchOrderAndItemList"
        if args.mode == "item"
        else "orderDataProfitSearchOrderList"
    )
    execute_tool_request(tool, params, args, command_label="ozon-profit")


def cmd_sales(args: argparse.Namespace) -> None:
    shop_ids = parse_int_list(args.shop_ids, "--shop-ids")
    if not shop_ids:
        raise MiaoshouError("--shop-ids is required")

    if args.mode == "daily":
        params: Dict[str, Any] = {
            "currency": args.currency,
            "dtStart": args.start,
            "dtEnd": args.end,
            "shopIds": shop_ids,
            "tzOffsetValue": args.tz_offset,
        }
        if args.hourly:
            params["isGetDtHourStat"] = "1"
        execute_tool_request("orderDataOrderStatSearchDtStat", params, args, command_label="sales")
        return

    page = validate_range(args.page, 1, 100000, "--page")
    page_size = validate_range(args.page_size, 1, 500, "--page-size")
    params = {
        "shopIds": shop_ids,
        "dtStart": args.start,
        "dtEnd": args.end,
        "saleDetailShowType": args.show_type,
        "page": page,
        "pageSize": page_size,
    }
    platforms = parse_str_list(args.platforms)
    if platforms:
        params["platformList"] = platforms
    if args.sku:
        params["goodsSkuOuterId"] = args.sku
        params["goodsSkuOuterIdRp"] = args.sku_match
    if args.name:
        params["goodsName"] = args.name
        params["goodsNameRp"] = args.name_match
    if args.sort_field:
        params["sortField"] = args.sort_field
    if args.sort_type:
        params["sortType"] = args.sort_type

    execute_tool_request("orderDataGoodsSkuSaleSearchSaleList", params, args, command_label="sales")


def cmd_collect_box(args: argparse.Namespace) -> None:
    if args.detail_id is not None:
        if args.scope == "common":
            execute_tool_request(
                "productCommonCollectBoxGetCommonCollectBoxDetail",
                {"commonCollectBoxDetailId": args.detail_id},
                args,
                command_label="collect-box",
            )
        else:
            execute_tool_request(
                "productCollectBoxOzonGetSiteCollectItemInfo",
                {"detailId": args.detail_id},
                args,
                command_label="collect-box",
            )
        return

    page = validate_range(args.page, 1, 100000, "--page")
    page_size = validate_range(args.page_size, 1, 500, "--page-size")

    if args.scope == "common":
        params: Dict[str, Any] = {"pageNo": page, "pageSize": page_size}
        flt: Dict[str, Any] = {}
        if args.tab:
            flt["tabPaneName"] = args.tab
        if args.source_item_id:
            flt["sourceItemIdKeyword"] = args.source_item_id
        if flt:
            params["filter"] = flt
        execute_tool_request(
            "productCommonCollectBoxGetCommonCollectBoxList",
            params,
            args,
            command_label="collect-box",
        )
        return

    params = {"pageNo": page, "pageSize": page_size}
    flt = {}
    if args.status:
        flt["status"] = args.status
    if args.source_item_id:
        flt["sourceItemIdKeyword"] = args.source_item_id
    if flt:
        params["filter"] = flt
    execute_tool_request(
        "productCollectBoxOzonSearchCollectBoxDetailList",
        params,
        args,
        command_label="collect-box",
    )


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def add_common_flags(parser: argparse.ArgumentParser, suppress_defaults: bool = False) -> None:
    sup = argparse.SUPPRESS
    parser.add_argument(
        "--config",
        default=sup if suppress_defaults else None,
        help="Path to miaoshou-mcp.json (fallback after MIAOSHOU_MCP_KEY env var)",
    )
    parser.add_argument(
        "--url",
        default=sup if suppress_defaults else None,
        help=f"Override MCP gateway URL (default: {DEFAULT_MCP_URL})",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=sup if suppress_defaults else DEFAULT_TIMEOUT,
        help=f"HTTP timeout in seconds (default: {int(DEFAULT_TIMEOUT)})",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        default=sup if suppress_defaults else False,
        help="Output raw structured JSON",
    )


def build_parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="miaoshou_cli.py",
        description="Zero-dependency CLI for Miaoshou ERP official Streamable HTTP MCP gateway.",
    )
    add_common_flags(root, suppress_defaults=False)

    common_sub = argparse.ArgumentParser(add_help=False)
    add_common_flags(common_sub, suppress_defaults=True)

    dry_run_parent = argparse.ArgumentParser(add_help=False)
    dry_run_parent.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Print sanitized JSON-RPC request preview without sending any network request",
    )

    sub = root.add_subparsers(dest="command", required=True)

    # ping
    p_ping = sub.add_parser("ping", parents=[common_sub, dry_run_parent], help="Check MCP connectivity (echo)")
    p_ping.set_defaults(func=cmd_ping)

    # shops
    p_shops = sub.add_parser("shops", parents=[common_sub, dry_run_parent], help="List authorized shops")
    p_shops.add_argument(
        "--platform",
        required=True,
        help="Platform code: ozon, tiktok, tiktokGlobal, pddkj, pddkjChoice, shopee, shopeeGlobal, mercadolibre",
    )
    p_shops.add_argument("--site", help="Optional platform site code (e.g., US, ID, PDDKJ)")
    p_shops.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p_shops.add_argument("--page-size", type=int, default=20, help="Page size 1..100 (default: 20)")
    p_shops.set_defaults(func=cmd_shops)

    # groups
    p_groups = sub.add_parser("groups", parents=[common_sub, dry_run_parent], help="List all 56 Miaoshou tool groups")
    p_groups.add_argument("--query", help="Filter groups by keyword in name or description")
    p_groups.set_defaults(func=cmd_groups)

    # tools
    p_tools = sub.add_parser("tools", parents=[common_sub, dry_run_parent], help="List tools and schemas in a group")
    p_tools.add_argument("--group", required=True, help="Group name from `groups` (e.g., orderPkgFetch)")
    p_tools.add_argument("--query", help="Filter tools by keyword in name or description")
    p_tools.add_argument("--full-schema", action="store_true", help="Display full parameter descriptions")
    p_tools.set_defaults(func=cmd_tools)

    # call
    p_call = sub.add_parser(
        "call",
        parents=[common_sub, dry_run_parent],
        help="Call any Miaoshou tool (write tools require --confirm-write)",
    )
    p_call.add_argument("tool_name", help="Exact tool name from `tools --group <group>`")
    p_call.add_argument("--params", help="JSON object string of tool arguments")
    p_call.add_argument("--params-file", help="Path to JSON file containing tool arguments")
    p_call.add_argument(
        "--confirm-write",
        action="store_true",
        default=False,
        help="Explicitly confirm execution of write/mutating tools",
    )
    p_call.set_defaults(func=cmd_call)

    # packages / orders
    p_pkg = sub.add_parser(
        "packages",
        aliases=["orders"],
        parents=[common_sub, dry_run_parent],
        help="Query order packages list or single package detail (read-only)",
    )
    p_pkg.add_argument("--package-id", type=int, help="Fetch detail for a single opOrderPackageId")
    p_pkg.add_argument("--platform", help="Platform filter (e.g., ozon, tiktok, shopee)")
    p_pkg.add_argument("--shop-ids", help="Comma-separated shop IDs (integers)")
    p_pkg.add_argument("--status", help="Package status (appPackageStatus)")
    p_pkg.add_argument("--tab", help="Top-level package tab (appPackageTab)")
    p_pkg.add_argument("--order-sns", help="Platform order SN(s), comma-separated")
    p_pkg.add_argument("--create-from", help="Miaoshou create time start (gmtCreateFrom)")
    p_pkg.add_argument("--create-to", help="Miaoshou create time end (gmtCreateTo)")
    p_pkg.add_argument("--modified-from", help="Miaoshou modified time start (gmtModifiedFrom)")
    p_pkg.add_argument("--modified-to", help="Miaoshou modified time end (gmtModifiedTo)")
    p_pkg.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p_pkg.add_argument("--page-size", type=int, default=20, help="Page size 10..200 (default: 20)")
    p_pkg.set_defaults(func=cmd_packages)

    # resell-accounts
    p_resell = sub.add_parser(
        "resell-accounts",
        parents=[common_sub, dry_run_parent],
        help="List 1688/sourcing resell accounts or addresses (read-only)",
    )
    p_resell.add_argument("--account-id", type=int, help="List shipping addresses for a specific resellerAccountId")
    p_resell.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p_resell.add_argument("--page-size", type=int, default=20, help="Page size 10..100 (default: 20)")
    p_resell.set_defaults(func=cmd_resell_accounts)

    # purchase-records
    p_pr = sub.add_parser(
        "purchase-records",
        parents=[common_sub, dry_run_parent],
        help="Query package purchase records or purchase orders (read-only)",
    )
    p_pr.add_argument(
        "--source",
        choices=["records", "purchase-orders"],
        default="records",
        help="Query package purchase records (default) or EWM purchase orders",
    )
    p_pr.add_argument("--detail", action="store_true", help="Fetch single purchase record detail")
    p_pr.add_argument("--purchase-sn", help="Purchase order SN (for detail lookup)")
    p_pr.add_argument("--waybill-code", help="Purchase logistics waybill code (for detail lookup)")
    p_pr.add_argument("--shop-ids", help="Comma-separated shop IDs")
    p_pr.add_argument("--purchase-platform", help="Purchase platform filter (e.g., 1688)")
    p_pr.add_argument("--status", help="Purchase order status")
    p_pr.add_argument("--seller", help="Supplier / seller keyword")
    p_pr.add_argument(
        "--sn-type",
        help="Search field: purchaseOrderSn, platformOrderSn, appPackageNo, waybillCode, platformOuterSkuId, etc.",
    )
    p_pr.add_argument("--sn-value", help="Search value matching --sn-type")
    p_pr.add_argument("--gmt-range-type", help="Time range type (e.g., gmtPurchaseOrderStart, gmtPay, gmtShip)")
    p_pr.add_argument("--from", dest="date_from", help="Time range start (gmtRangeFrom)")
    p_pr.add_argument("--to", dest="date_to", help="Time range end (gmtRangeTo)")
    p_pr.add_argument("--forwarder-id", type=int, help="Forwarder ID")
    p_pr.add_argument("--abnormal-only", action="store_true", help="Filter abnormal records only")
    p_pr.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p_pr.add_argument("--page-size", type=int, default=20, help="Page size 10..500 (default: 20)")
    p_pr.set_defaults(func=cmd_purchase_records)

    # warehouses
    p_wh = sub.add_parser(
        "warehouses",
        parents=[common_sub, dry_run_parent],
        help="List self-operated, supplier, third-party auth, or FBT/FBA warehouses (read-only)",
    )
    p_wh.add_argument(
        "--type",
        choices=["self", "supplier", "third-auth", "platform"],
        default="self",
        help="Warehouse category (default: self)",
    )
    p_wh.add_argument(
        "--platform-type",
        choices=["FBT", "FBA"],
        default="FBT",
        help="Platform warehouse type when --type=platform (default: FBT)",
    )
    p_wh.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p_wh.add_argument("--page-size", type=int, default=20, help="Page size 10..100 (default: 20)")
    p_wh.set_defaults(func=cmd_warehouses)

    # ozon-profit
    p_profit = sub.add_parser(
        "ozon-profit",
        parents=[common_sub, dry_run_parent],
        help="Query Ozon order or order+item profit details (read-only)",
    )
    p_profit.add_argument("--mode", choices=["order", "item"], default="order", help="Profit granularity (default: order)")
    p_profit.add_argument("--platform", default="ozon", help="Platform code (default: ozon)")
    p_profit.add_argument("--shop-ids", required=True, help="Comma-separated shop IDs (required)")
    p_profit.add_argument(
        "--gmt-type",
        default="start",
        help="Time type: start, pay, delivery, lastDelivery, purchase, purchaseDelivery, settlement (default: start)",
    )
    p_profit.add_argument("--from", dest="date_from", required=True, help="Start time (gmtStartFrom)")
    p_profit.add_argument("--to", dest="date_to", required=True, help="End time (gmtStartTo)")
    p_profit.add_argument("--status", help="Comma-separated order statuses (e.g., wait_seller_send,finished)")
    p_profit.add_argument("--order-sns", help="Platform order SN(s), comma-separated")
    p_profit.add_argument("--tracking-nos", help="Tracking number(s), comma-separated")
    p_profit.add_argument("--settle-status", type=int, choices=[1, 2], help="1=settled, 2=unsettled")
    p_profit.add_argument("--sort-field", help="Sort field")
    p_profit.add_argument("--sort-type", choices=["asc", "desc"], help="Sort direction")
    p_profit.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p_profit.add_argument("--page-size", type=int, default=20, help="Page size 1..500 (default: 20)")
    p_profit.set_defaults(func=cmd_ozon_profit)

    # sales
    p_sales = sub.add_parser(
        "sales",
        parents=[common_sub, dry_run_parent],
        help="Query SKU sales analysis or daily order stats (read-only)",
    )
    p_sales.add_argument("--mode", choices=["sku", "daily"], default="sku", help="sku (default) or daily order stats")
    p_sales.add_argument("--shop-ids", required=True, help="Comma-separated shop IDs (required)")
    p_sales.add_argument("--start", required=True, help="Start date (dtStart, e.g., 2026-01-01)")
    p_sales.add_argument("--end", required=True, help="End date (dtEnd, e.g., 2026-01-31)")
    p_sales.add_argument("--platforms", help="Comma-separated platformList for sku mode (e.g., ozon)")
    p_sales.add_argument("--show-type", default="byDay", help="saleDetailShowType for sku mode (default: byDay)")
    p_sales.add_argument("--sku", help="Filter by goodsSkuOuterId")
    p_sales.add_argument("--sku-match", choices=["ss", "eq"], default="ss", help="SKU match type (default: ss)")
    p_sales.add_argument("--name", help="Filter by goodsName")
    p_sales.add_argument("--name-match", choices=["ss", "eq"], default="ss", help="Name match type (default: ss)")
    p_sales.add_argument("--sort-field", help="Sort field: orderSaleD7, orderSaleD30, orderSaleCount")
    p_sales.add_argument("--sort-type", choices=["asc", "desc"], help="Sort direction")
    p_sales.add_argument("--currency", default="CNY", help="Currency for daily mode (default: CNY)")
    p_sales.add_argument("--tz-offset", type=int, default=8, help="Timezone offset for daily mode (default: 8)")
    p_sales.add_argument("--hourly", action="store_true", help="Include hourly stats when daily range is 1 day")
    p_sales.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p_sales.add_argument("--page-size", type=int, default=20, help="Page size 1..500 (default: 20)")
    p_sales.set_defaults(func=cmd_sales)

    # collect-box
    p_cb = sub.add_parser(
        "collect-box",
        parents=[common_sub, dry_run_parent],
        help="Query Ozon or Common collect box list / item detail (read-only)",
    )
    p_cb.add_argument("--scope", choices=["ozon", "common"], default="ozon", help="Collect box scope (default: ozon)")
    p_cb.add_argument("--detail-id", type=int, help="Fetch detail for a single collect box item ID")
    p_cb.add_argument(
        "--status",
        help="Ozon status filter: notPublished, timingPublish, published",
    )
    p_cb.add_argument(
        "--tab",
        help="Common collect box tabPaneName: all, noClaimed, claimed, collectFail, collectSuccess",
    )
    p_cb.add_argument("--source-item-id", help="Filter by sourceItemIdKeyword")
    p_cb.add_argument("--page", type=int, default=1, help="Page number (default: 1)")
    p_cb.add_argument("--page-size", type=int, default=20, help="Page size 1..500 (default: 20)")
    p_cb.set_defaults(func=cmd_collect_box)

    return root


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "json_output", False))

    try:
        args.func(args)
        return 0
    except WriteGuardError as exc:
        payload = {
            "blocked": True,
            "error": "write_guard_blocked",
            "tool": exc.tool_name,
            "reason": exc.reason,
            "params_preview": exc.sanitized_params,
            "hint": "Re-run with --confirm-write after explicit user approval, or use --dry-run to preview the request.",
        }
        if as_json:
            print(json.dumps(payload, ensure_ascii=False, indent=2), file=sys.stderr)
        else:
            print(
                f"[BLOCKED] Write guardrail prevented executing '{exc.tool_name}' ({exc.reason}).\n"
                f"Sanitized params preview:\n{json.dumps(exc.sanitized_params, ensure_ascii=False, indent=2)}\n"
                "Re-run with --confirm-write after explicit human confirmation, or --dry-run to inspect the payload.",
                file=sys.stderr,
            )
        return 2
    except ConfigError as exc:
        msg = redact_secrets(str(exc))
        if as_json:
            print(json.dumps({"error": "config_error", "message": msg}, ensure_ascii=False, indent=2), file=sys.stderr)
        else:
            print(msg, file=sys.stderr)
        return 1
    except MiaoshouError as exc:
        msg = redact_secrets(str(exc))
        if as_json:
            print(json.dumps({"error": type(exc).__name__, "message": msg}, ensure_ascii=False, indent=2), file=sys.stderr)
        else:
            print(f"Error: {msg}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
