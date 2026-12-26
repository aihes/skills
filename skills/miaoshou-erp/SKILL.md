---
name: miaoshou-erp
description: Zero-dependency Python CLI for operating Miaoshou ERP (妙手 ERP) via its official Streamable HTTP MCP gateway (https://j.erp.91miaoshou.com/mcp) without configuring an MCP server. Use when the user wants to query or manage Miaoshou ERP shops (Ozon, TikTok, Shopee, TEMU, SHEIN, Mercado Libre), order packages, logistics tracking, waybills, shipping, 1688 sourcing/resell accounts, purchase records/orders, self-operated or third-party forwarder warehouses, Ozon/common collect boxes, or Ozon profit and SKU sales analytics. Includes a built-in fail-safe write guardrail requiring explicit human confirmation (--confirm-write) for any mutating, shipping, waybill, purchasing, or publishing tool. Triggers: 妙手, 妙手ERP, 妙手 MCP, miaoshou, miaoshou-erp, Ozon 订单, Ozon 利润, Ozon 采集箱, 1688 货源账号, 采购记录, 货代代发, 跨境电商 ERP, 申请运单, 包裹发货.
---

# Miaoshou ERP CLI (`miaoshou-erp`)

Operate **Miaoshou ERP (妙手 ERP)** directly from any agent shell through its official Streamable HTTP MCP gateway (`https://j.erp.91miaoshou.com/mcp`) using **zero third-party Python dependencies** (Python 3 stdlib only, macOS/Linux compatible) and **no MCP server configuration required**.

## Key Capabilities & Built-In Safety

- **Zero dependencies**: `scripts/miaoshou_cli.py` uses only the Python 3 standard library (`urllib`, `json`, `argparse`). Supports both `application/json` and `text/event-stream` (SSE) MCP responses plus `Mcp-Session-Id` sessions.
- **Full 56-group coverage**: Inspect all 56 Miaoshou ERP tool groups dynamically (`groups` / `tools`) and invoke any business tool (`call`), plus ergonomic read-only shortcuts for Ozon, packages, 1688 resell accounts, purchase records, warehouses, profit, sales, and collect boxes.
- **Fail-safe write guardrail**: Every mutating/write tool (shipping, waybill apply/fetch, order/purchase creation, 1688 ordering, product publishing, collect-box edits/deletes, customs/note edits, and unknown non-read verbs) is **blocked by default** (exit code `2`) with a sanitized parameter preview. Real execution requires explicit `--confirm-write`.
- **Automatic secret redaction**: `X-Mcp-Key`, `mcp_*` keys, and sensitive fields are scrubbed from all error logs, dry-run previews, and guardrail outputs.

## 1. Credential Setup

### Obtain your `X-Mcp-Key`
Log in to Miaoshou ERP web console:
**更多 → 系统管理 → MCP管理 → 开启并生成配置** (More → System Management → MCP Management → Enable & Generate Config) and copy the generated `X-Mcp-Key`.

### Loading Priority (Highest → Lowest)

1. **Environment variables** (recommended for CI / ephemeral agent sessions):
   ```bash
   export MIAOSHOU_MCP_KEY="mcp_your_key_here"
   # Optional overrides:
   export MIAOSHOU_MCP_URL="https://j.erp.91miaoshou.com/mcp"
   export MIAOSHOU_MCP_HEADER="X-Mcp-Key"
   ```
2. **Explicit config file flag**:
   ```bash
   python3 scripts/miaoshou_cli.py --config /path/to/miaoshou-mcp.json ping
   ```
3. **Default local config file** (`~/.local/share/miaoshou-ops/miaoshou-mcp.json`, lock permissions with `chmod 600`):
   ```json
   {
     "url": "https://j.erp.91miaoshou.com/mcp",
     "header": "X-Mcp-Key",
     "api_key": "mcp_your_key_here"
   }
   ```

> **Security rule**: Never commit `miaoshou-mcp.json`, paste `mcp_*` keys into prompts/logs, or include real shop/customer private data in repository fixtures.

## 2. Quickstart Commands

All commands support `--json` (raw structured JSON for programmatic parsing) and `--dry-run` (prints the sanitized JSON-RPC payload without sending any HTTP request).

```bash
# 1. Verify connectivity (calls `echo`)
python3 scripts/miaoshou_cli.py ping

# 2. List authorized shops for a platform (ozon, tiktok, tiktokGlobal, shopee, pddkj, pddkjChoice, mercadolibre)
python3 scripts/miaoshou_cli.py shops --platform ozon --page 1 --page-size 20

# 3. Search all 56 Miaoshou business tool groups
python3 scripts/miaoshou_cli.py groups
python3 scripts/miaoshou_cli.py groups --query ozon

# 4. Inspect tools and required parameters inside a group
python3 scripts/miaoshou_cli.py tools --group orderPkgFetch
python3 scripts/miaoshou_cli.py tools --group orderPkgWaybill --full-schema

# 5. Invoke any Miaoshou tool directly (read-only executes immediately; write tools are guarded)
python3 scripts/miaoshou_cli.py call orderPackageFetchSearchPackageList \
  --params '{"page": 1, "pageSize": 10, "platform": "ozon"}' --json
```

### Read-Only Shortcut Subcommands

| Command | Underlying Tool(s) | Typical Use |
|---|---|---|
| `packages` (alias `orders`) | `orderPackageFetchSearchPackageList` / `orderPackageFetchGetPackageInfo` | List order packages (`--platform ozon --page-size 20 --order-sns ...`) or fetch one (`--package-id <id>`) |
| `resell-accounts` | `resellAccountFetchSearchResellerAccountPage` / `resellAccountFetchGetResellerAccountAddressList` | List bound 1688/sourcing accounts or query shipping addresses (`--account-id <id>`) |
| `purchase-records` | `orderPurchaseOrderPurchaseRecordSearchList` / `GetDetail` / `ewmGoodsPurchaseOrderFetchSearchGoodsPurchaseOrderPage` | Audit package purchase records, lookup by `--purchase-sn`/`--waybill-code`, or list EWM purchase orders (`--source purchase-orders`) |
| `warehouses` | `ewmWarehouseFetchSearchWarehousePage` / `SupplierWarehouseList` / `ewmThirdWarehouseFetchSearch*` | Query `--type self`, `supplier`, `third-auth`, or `platform` (`--platform-type FBT\|FBA`) |
| `ozon-profit` | `orderDataProfitSearchOrderList` / `orderDataProfitSearchOrderAndItemList` | Query Ozon order-level (`--mode order`) or order+item (`--mode item`) profit metrics |
| `sales` | `orderDataGoodsSkuSaleSearchSaleList` / `orderDataOrderStatSearchDtStat` | Query SKU sales breakdown (`--mode sku`) or daily order stats (`--mode daily`) |
| `collect-box` | `productCollectBoxOzonSearchCollectBoxDetailList` / `productCommonCollectBoxGetCommonCollectBoxList` | Browse `--scope ozon` or `--scope common` collect boxes or inspect one item (`--detail-id <id>`) |

## 3. High-Frequency Read-Only Workflows (Ozon + 1688 + 货代代发)

### Workflow A: Daily Ozon Order & Package Health Check
1. Resolve authorized Ozon `shopId`(s):
   ```bash
   python3 scripts/miaoshou_cli.py shops --platform ozon --json
   ```
2. Pull recent Ozon packages (note `pageSize` must be `10..200`):
   ```bash
   python3 scripts/miaoshou_cli.py packages --platform ozon --page 1 --page-size 20
   ```
3. Inspect a single package or its logistics tracking trace (read-only):
   ```bash
   python3 scripts/miaoshou_cli.py packages --package-id <opOrderPackageId> --json
   python3 scripts/miaoshou_cli.py call orderPackageLogisticsGetTrackingList \
     --params '{"opOrderPackageId": <opOrderPackageId>}'
   ```

### Workflow B: 1688 Sourcing & Forwarder (货代) Reconciliation
1. Check bound 1688 resell accounts and forwarder receiving addresses:
   ```bash
   python3 scripts/miaoshou_cli.py resell-accounts
   python3 scripts/miaoshou_cli.py resell-accounts --account-id <resellerAccountId>
   ```
2. Inspect authorized third-party/forwarder warehouses and self-operated warehouses:
   ```bash
   python3 scripts/miaoshou_cli.py warehouses --type third-auth
   python3 scripts/miaoshou_cli.py warehouses --type self
   ```
3. Audit 1688 purchase records linked to Ozon packages (or filter abnormal records):
   ```bash
   python3 scripts/miaoshou_cli.py purchase-records --purchase-platform 1688 --page 1 --page-size 20
   python3 scripts/miaoshou_cli.py purchase-records --abnormal-only --page 1 --page-size 20
   python3 scripts/miaoshou_cli.py purchase-records --detail --purchase-sn <purchaseOrderSn>
   ```
4. Check available offline/online logistics channels before any fulfillment decision (read-only):
   ```bash
   python3 scripts/miaoshou_cli.py call orderLogisticsAgentManageGetEnableOfflineProductList \
     --params '{"opOrderPackageIds": [<opOrderPackageId>]}'
   ```

### Workflow C: Ozon Profit, Sales & Collect-Box Audit
```bash
# Ozon order-level profit for a date range
python3 scripts/miaoshou_cli.py ozon-profit \
  --shop-ids <shopId> --gmt-type start \
  --from "2026-01-01 00:00:00" --to "2026-01-31 23:59:59"

# SKU sales breakdown (byDay)
python3 scripts/miaoshou_cli.py sales \
  --mode sku --shop-ids <shopId> --platforms ozon \
  --start 2026-01-01 --end 2026-01-31

# Ozon collect box (unpublished listings)
python3 scripts/miaoshou_cli.py collect-box --scope ozon --status notPublished --page 1 --page-size 20
```

## 4. Write-Operation Safety Red Line (写操作二次确认红线)

**Never execute write operations autonomously.** Any tool that mutates ERP state, triggers logistics/waybill actions, places 1688/purchase orders, ships packages, edits customs/notes, or publishes/deletes listings is blocked by default.

Mandatory 3-step protocol for any write tool:
1. **Inspect schema first**: Run `tools --group <groupName> --full-schema` to verify exact required fields and enums.
2. **Dry-run preview**: Run `call <toolName> --params '...' --dry-run` and show the target tool, affected IDs (package/order/shop/SKU), and sanitized parameters to the user.
3. **Explicit human confirmation**: Only after the user explicitly approves the exact action and IDs, re-run with `--confirm-write`:
   ```bash
   python3 scripts/miaoshou_cli.py call <writeToolName> \
     --params '<json>' --confirm-write
   ```

High-risk tool families always guarded (exit code `2` without `--confirm-write`):
- **Shipping & Waybills**: `orderPackageShipPackageShipPackages`, `orderPackageLogisticsApply`, `orderPackageLogisticsBatchApply`, `orderPackageLogisticsGetWaybill`, `orderPackageLogisticsBatchGetWaybill`, `orderPackageLogisticsSaveLogisticsAgentProduct`
- **Purchase & 1688 Ordering**: `ewmGoodsPurchaseOrderOperate*`, `batchAdd1688GoodsPurchaseOrderByGoodsPurchaseOrderIds`, `updateGoodsPurchaseOrderOuterShipping`
- **Publishing & Collect-Box Mutations**: `productCollectBoxOzonSaveMoveCollectTask`, `productCollectBoxOzonSaveSiteDetailData`, `productCollectBoxOzonCreateCollectBoxItem`, `productCommonCollectBoxClaimed`, `productCommonCollectBoxFetchItem`, `productCommonCollectBoxBatchDeleteCommonCollectBoxDetail`, etc.
- **Package/Order Edits**: `orderItemCustomsDeclarationBatchSaveCustomDeclaration`, `orderPackageBaseInfoModifySave*`

## 5. Full Tool Group Catalog

For the complete 56-group quick reference and read/write classification across the 16 core business groups, read [references/tool-groups.md](references/tool-groups.md).

## 6. Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| `未找到妙手 ERP MCP 凭据` (exit 1) | Neither `MIAOSHOU_MCP_KEY`, `--config`, nor `~/.local/share/miaoshou-ops/miaoshou-mcp.json` is set | Configure `MIAOSHOU_MCP_KEY` or create `~/.local/share/miaoshou-ops/miaoshou-mcp.json` (`chmod 600`) |
| `HTTP 401` / `HTTP 403` | Expired/revoked `X-Mcp-Key` or MCP disabled in Miaoshou console | Re-enable and regenerate key in 妙手后台「更多 → 系统管理 → MCP管理」 |
| `[BLOCKED] Write guardrail prevented executing ...` (exit 2) | Target tool is write-classified and `--confirm-write` was not passed | Preview with `--dry-run`, obtain user approval, then re-run with `--confirm-write` |
| `--page-size must be between 10 and 200` | Miaoshou ERP enforces minimum `pageSize=10` on several search APIs (`packages`, `resell-accounts`, `purchase-records`, `warehouses`) | Pass `--page-size 10` or higher (default is `20`) |
| Tool parameter validation error from gateway | Missing required field or wrong type (e.g., `shopIds` requires JSON integer array `[12345]`, not strings) | Run `tools --group <groupName> --full-schema` to verify exact types and constraints |
| Network timeout | Slow upstream Miaoshou report query | Pass `--timeout 60` and narrow date range (`--from`/`--to`) or `pageSize` |
