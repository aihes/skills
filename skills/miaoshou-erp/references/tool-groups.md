# Miaoshou ERP MCP Tool Groups Reference

Complete quick-reference catalog of Miaoshou ERP's official Streamable HTTP MCP gateway (`https://j.erp.91miaoshou.com/mcp`):
- **5 top-level meta tools** (`echo`, `productShopGetShopList`, `getToolGroupList`, `getToolListByGroup`, `callTool`)
- **56 business tool groups** (discoverable live via `python3 scripts/miaoshou_cli.py groups`)
- **16 core business groups** detailed below with read/write guardrail status

---

## 1. Top-Level Meta Tools

| Tool Name | Access | Purpose |
|---|---|---|
| `echo` | READ | Gateway connectivity check (returns `ok`) |
| `productShopGetShopList` | READ | List authorized shops (`platform`, `pageNo`, `pageSize`, optional `site`) |
| `getToolGroupList` | READ | List all 56 business tool groups |
| `getToolListByGroup` | READ | List tools and `inputSchema` inside a `groupName` |
| `callTool` | PROXY | Invoke any business tool (`toolName`, `params`); write guardrail inspects inner `toolName` |

Supported `platform` values for `productShopGetShopList`:
- `ozon` (Ozon)
- `tiktok` (TikTok 普通店铺) / `tiktokGlobal` (TikTok 全球店铺)
- `shopee` (Shopee) / `shopeeGlobal` (Shopee 全球)
- `pddkj` (TEMU 全托) / `pddkjChoice` (TEMU 半托)
- `mercadolibre` (美客多)

---

## 2. All 56 Business Tool Groups

### Product / Collect Box / Publishing (28 groups)

| # | Group Name | Description |
|---|---|---|
| 1 | `productAiPolish` | 商品/AI公共服务/AI润色 |
| 2 | `productAiImage` | 商品/AI公共服务/图片处理 |
| 3 | `productMercadolibrePublish` | 商品/Mercadolibre采集箱/发布产品 |
| 4 | `productMercadolibreCollectBox` | 商品/Mercadolibre采集箱/采集箱 |
| 5 | `productOzonPublish` | 商品/OZON采集箱/产品发布 |
| 6 | `productOzonCollectBox` | 商品/OZON采集箱/采集箱 |
| 7 | `productShopeePublish` | 商品/Shopee采集箱/商品发布 |
| 8 | `productShopeeCollectBox` | 商品/Shopee采集箱/采集箱 |
| 9 | `productTemuFullPublish` | 商品/TEMU全托采集箱/产品发布 |
| 10 | `productTemuFullCarModel` | 商品/TEMU全托采集箱/车型库 |
| 11 | `productTemuFullCollectBox` | 商品/TEMU全托采集箱/采集箱 |
| 12 | `productTemuSemiPublish` | 商品/TEMU半托采集箱/商品发布 |
| 13 | `productTemuSemiCarModel` | 商品/TEMU半托采集箱/车型库 |
| 14 | `productTemuSemiCollectBox` | 商品/TEMU半托采集箱/采集箱 |
| 15 | `productTiktokPublish` | 商品/TK采集箱/产品发布 |
| 16 | `productTiktokPricingTemplate` | 商品/TK采集箱/定价模板 |
| 17 | `productTiktokCollectBox` | 商品/TK采集箱/采集箱 |
| 18 | `productCommonCollectBox` | 商品/公共采集箱 |
| 19 | `productPictureSpace` | 商品/图片空间 |
| 20 | `productShopeeGlobalItem` | 商品/在线产品管理/Shopee全球在线产品管理 |
| 21 | `productSheinFullCollectBox` | 商品/SHEIN全托采集箱/采集箱 |
| 22 | `productSheinFullItemTemplate` | 商品/SHEIN全托采集箱/产品模板 |
| 23 | `productSheinFullPublish` | 商品/SHEIN全托采集箱/产品发布 |
| 24 | `productSheinFullPricingTemplate` | 商品/SHEIN全托采集箱/定价模板 |
| 25 | `productSheinSemiCollectBox` | 商品/SHEIN半托采集箱/采集箱 |
| 26 | `productSheinSemiItemTemplate` | 商品/SHEIN半托采集箱/产品模板 |
| 27 | `productSheinSemiPublish` | 商品/SHEIN半托采集箱/产品发布 |
| 28 | `productSheinSemiPricingTemplate` | 商品/SHEIN半托采集箱/定价模板 |

### Orders / Packages / Fulfillment (8 groups)

| # | Group Name | Description |
|---|---|---|
| 29 | `orderPkgWaybill` | 包裹/包裹/运单 |
| 30 | `orderPkgBaseInfo` | 包裹/包裹/基础信息修改 |
| 31 | `orderPkgFetch` | 包裹/包裹/获取包裹 |
| 32 | `orderPkgShip` | 包裹/包裹/发货 |
| 33 | `orderPkgGoods` | 包裹/包裹/商品 |
| 34 | `orderAfterSales` | 包裹/售后 |
| 35 | `orderFulfillmentBase` | 包裹/履约/基础管理 |
| 36 | `orderPurchaseRecord` | 包裹/采购记录 |

### Purchasing & Sourcing (3 groups)

| # | Group Name | Description |
|---|---|---|
| 37 | `purchaseOrder` | 采购/采购单 |
| 38 | `purchaseSupplier` | 采购/供应商 |
| 56 | `resellAccount` | 货源账号 |

### Warehousing & Inventory (12 groups)

| # | Group Name | Description |
|---|---|---|
| 39 | `ewmWarehouse` | 仓储/仓库/自营仓仓库 |
| 40 | `ewmThirdWarehouse` | 仓储/仓库/三方仓仓库 |
| 41 | `ewmGoodsOutIn` | 仓储/出入库 |
| 42 | `ewmGoods` | 仓储/商品/商品 |
| 43 | `ewmGoodsSku` | 仓储/商品/商品sku |
| 44 | `ewmGoodsGroup` | 仓储/商品/商品分组 |
| 45 | `ewmGoodsBrand` | 仓储/商品/商品品牌 |
| 46 | `ewmPackaging` | 仓储/商品包材 |
| 47 | `ewmStorage` | 仓储/库存/自营仓库存 |
| 48 | `ewmThirdStorage` | 仓储/库存/三方仓sku库存 |
| 49 | `ewmGoodsTurnoverStat` | 仓储/数据统计/商品周转分析 |
| 50 | `ewmSalesStat` | 仓储/数据统计/销售数据 |

### Data / Profit / Sales Analytics (5 groups)

| # | Group Name | Description |
|---|---|---|
| 51 | `dataOrder` | 数据/订单 |
| 52 | `dataProfitOzon` | 数据/利润/Ozon |
| 53 | `dataProfitShopee` | 数据/利润/Shopee |
| 54 | `dataProfitTiktok` | 数据/利润/Tiktok |
| 55 | `dataSales` | 数据/销量 |

---

## 3. Core 16 Groups: Tool & Guardrail Matrix

Use `python3 scripts/miaoshou_cli.py tools --group <groupName> --full-schema` to retrieve live parameter schemas at any time.

### `orderPkgFetch` (包裹/获取包裹)
- `[READ]` `orderPackageFetchSearchPackageList` — Required: `page`, `pageSize` (10..200). CLI shortcut: `packages` / `orders`.
- `[READ]` `orderPackageFetchGetPackageInfo` — Required: `opOrderPackageId`. CLI shortcut: `packages --package-id <id>`.

### `orderPkgWaybill` (包裹/运单)
- `[READ]` `orderPackageLogisticsGetTrackingList` — Required: `opOrderPackageId`.
- `[WRITE]` `orderPackageLogisticsApply` — Apply waybill number (`opOrderPackageId`).
- `[WRITE]` `orderPackageLogisticsBatchApply` — Batch apply waybill numbers (`opOrderPackageIds`).
- `[WRITE]` `orderPackageLogisticsSaveLogisticsAgentProduct` — Assign logistics channel (`opOrderPackageIds`, `logisticsAgentAuthConfigId`, `type`, `packageWeightAndDimension`).
- `[WRITE]` `orderPackageLogisticsGetWaybill` — Fetch waybill label (`opOrderPackageId`).
- `[WRITE]` `orderPackageLogisticsBatchGetWaybill` — Batch fetch waybill labels (`opOrderPackageIds`).

### `orderPkgShip` (包裹/发货)
- `[WRITE]` `orderPackageShipPackageShipPackages` — Ship packages (`opOrderPackageIds`, `isVirtualShipment`, `tiktokLocalShopShipType`).

### `orderPkgBaseInfo` (包裹/基础信息修改)
- `[WRITE]` `orderItemCustomsDeclarationBatchSaveCustomDeclaration` — Batch save customs declaration.
- `[WRITE]` `orderPackageBaseInfoModifySaveOrderPackageAppNote` — Save local package note.
- `[WRITE]` `orderPackageBaseInfoModifySaveSellerNote` — Save seller note.

### `orderFulfillmentBase` (包裹/履约/基础管理)
- `[READ]` `orderLogisticsAgentManageGetEnableOfflineProductList` — List enabled offline logistics channels.
- `[READ]` `orderLogisticsAgentManageGetEnableOnlineProductList` — List enabled online logistics channels.

### `orderPurchaseRecord` (包裹/采购记录)
- `[READ]` `orderPurchaseOrderPurchaseRecordSearchList` — Required: `page`, `pageSize` (10..500). CLI shortcut: `purchase-records`.
- `[READ]` `orderPurchaseOrderPurchaseRecordGetDetail` — Params: `purchaseOrderSn` / `waybillCode`. CLI shortcut: `purchase-records --detail`.

### `resellAccount` (货源账号)
- `[READ]` `resellAccountFetchSearchResellerAccountPage` — Required: `page`, `pageSize` (10..100). CLI shortcut: `resell-accounts`.
- `[READ]` `resellAccountFetchGetResellerAccountAddressList` — Required: `resellerAccountId`. CLI shortcut: `resell-accounts --account-id <id>`.

### `purchaseOrder` (采购/采购单)
- `[READ]` `ewmGoodsPurchaseOrderFetchSearchGoodsPurchaseOrderPage` — CLI shortcut: `purchase-records --source purchase-orders`.
- `[READ]` `searchGoodsPurchaseOrderReceivePage` — Purchase receiving records.
- `[READ]` `searchGoodsPurchaseSuggestPage` — Stock-up / out-of-stock purchase suggestions.
- `[READ]` `ewmSupplierFetchGetAli1688ItemBySourceUrl` — Parse 1688 SKU list from source URL.
- `[WRITE]` `ewmGoodsPurchaseOrderOperateAddGoodsPurchaseOrder` — Create purchase order.
- `[WRITE]` `ewmGoodsPurchaseOrderOperateBatchAdd1688GoodsPurchaseOrder` — Create 1688 purchase order(s).
- `[WRITE]` `batchAdd1688GoodsPurchaseOrderByGoodsPurchaseOrderIds` — Place order(s) on 1688.
- `[WRITE]` `ewmGoodsPurchaseOrderOperateUpdateGoodsPurchaseOrder` — Update purchase order.
- `[WRITE]` `ewmGoodsPurchaseOrderOperateCancelGoodsPurchaseOrder` — Cancel purchase order.
- `[WRITE]` `ewmGoodsPurchaseOrderOperateFinishGoodsPurchaseOrder` — Mark purchase order finished.
- `[WRITE]` `ewmGoodsPurchaseOrderOperateAddGoodsPurchaseOrderShipping` — Fill tracking number.
- `[WRITE]` `ewmGoodsPurchaseOrderOperateUpdateGoodsPurchaseOrderShipping` — Update tracking info.
- `[WRITE]` `updateGoodsPurchaseOrderOuterShipping` — Update outer platform shipping info.

### `ewmWarehouse` & `ewmThirdWarehouse` (自营仓 / 三方仓)
- `[READ]` `ewmWarehouseFetchSearchWarehousePage` — CLI shortcut: `warehouses --type self`.
- `[READ]` `ewmWarehouseFetchSupplierWarehouseList` — CLI shortcut: `warehouses --type supplier`.
- `[READ]` `ewmThirdWarehouseFetchSearchThirdProviderAuthPage` — CLI shortcut: `warehouses --type third-auth`.
- `[READ]` `ewmThirdWarehouseFetchSearchPlatformWarehousePage` — CLI shortcut: `warehouses --type platform --platform-type FBT|FBA`.

### `dataOrder`, `dataProfitOzon`, `dataSales` (订单 / 利润 / 销量数据)
- `[READ]` `orderDataOrderStatSearchDtStat` — Daily order stats. CLI shortcut: `sales --mode daily`.
- `[READ]` `orderDataOrderStatSearchItemStatList` — Product-level order analytics.
- `[READ]` `orderDataProfitSearchOrderList` — Ozon order-level profit. CLI shortcut: `ozon-profit --mode order`.
- `[READ]` `orderDataProfitSearchOrderAndItemList` — Ozon order+item profit. CLI shortcut: `ozon-profit --mode item`.
- `[READ]` `orderDataGoodsSkuSaleSearchSaleList` — SKU sales analysis. CLI shortcut: `sales --mode sku`.

### `productOzonCollectBox`, `productOzonPublish`, `productCommonCollectBox` (采集箱 / 发布)
- `[READ]` `productCollectBoxOzonSearchCollectBoxDetailList` — CLI shortcut: `collect-box --scope ozon`.
- `[READ]` `productCollectBoxOzonGetSiteCollectItemInfo` — CLI shortcut: `collect-box --scope ozon --detail-id <id>`.
- `[READ]` `productCollectBoxOzonGetCategoryList` / `GetCategoryAttributes` / `GetShopWarehouseInfoList` / `GetAccountSettingEditCurrency`
- `[READ]` `productCollectBoxOzonSearchMoveCollectList` — Publish history list.
- `[READ]` `productCommonCollectBoxGetCommonCollectBoxList` — CLI shortcut: `collect-box --scope common`.
- `[READ]` `productCommonCollectBoxGetCommonCollectBoxDetail` — CLI shortcut: `collect-box --scope common --detail-id <id>`.
- `[WRITE]` `productCollectBoxOzonSaveSiteDetailData` / `CreateCollectBoxItem` / `SaveMoveCollectTask`
- `[WRITE]` `productCommonCollectBoxAddCommonCollectBoxDetail` / `EditCommonCollectBoxDetail` / `BatchDeleteCommonCollectBoxDetail` / `Claimed` / `FetchItem`
