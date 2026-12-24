# 发布数据集开放接口（P2-1 / 对外服务治理）

面向驾驶舱等应用提供的只读接口，只能读取状态为 `PUBLISHED` 的数据集，不提供任何修改、发布、删除能力。

## 基础信息

- 基础地址：`http://127.0.0.1:8000/open-api`
- 鉴权方式：请求头 `X-API-Key: <token>`，或 `Authorization: Bearer <token>`
- 调用方密钥：在平台“对外服务 → 调用方与授权”中注册调用方后生成 API Key；每个调用方独立配置授权数据集、限流、并发和自动降级策略
- 内置调用方：兼容旧版 `.env` 的 `OPEN_API_TOKEN`，首次启动自动创建，可在平台中轮换密钥
- 授权规则：调用方只能访问被授权的已发布数据集；列表接口只返回已授权数据集
- 已开启 CORS，本地网页或驾驶舱可直接跨域调用
- 数据预览实时查询 `water_dw.cdm`，返回结果中带数据集版本号
- 预览仅支持指标来源资产自身的字段作为维度；时间字段必须提供 `time_grain`
- 请求响应头会返回 `X-Request-Id`，可在“调用日志”中检索该 Request ID 定位问题
- 错误响应会记录错误码：`UNAUTHORIZED`、`CLIENT_DISABLED`、`FORBIDDEN`、`RATE_LIMITED`、`CONCURRENCY_LIMITED`、`AUTO_DEGRADED`、`BAD_REQUEST`、`NOT_FOUND`、`UPSTREAM_ERROR`

## 治理策略

- 限流：按调用方配置每分钟请求上限（`rate_limit_qpm`），超过返回 429 `RATE_LIMITED`
- 并发：按调用方配置最大并发数（`concurrency_limit`），超过返回 429 `CONCURRENCY_LIMITED`
- 自动降级：60 秒内限流/并发违规达到 `violation_threshold` 后，调用方进入 `degrade_seconds` 秒降级期；降级期间仅禁止 `preview` 预览接口，返回 503 `AUTO_DEGRADED`，轻量元数据接口仍可调用
- 管理端可在“调用方与授权”查看状态并重置降级
- 当前限流/并发状态为单进程内存实现，适合当前单实例部署；多实例部署需要改为 Redis 等共享存储

## 管理接口（平台登录鉴权）

- `GET /api/v1/open-clients`：调用方列表
- `POST /api/v1/open-clients`：注册调用方并生成 API Key
- `GET /api/v1/open-clients/{id}`：调用方详情、密钥、授权数据集
- `PATCH /api/v1/open-clients/{id}`：编辑调用方及保护策略
- `POST /api/v1/open-clients/{id}/rotate-key`：轮换 API Key
- `PUT /api/v1/open-clients/{id}/datasets`：设置授权数据集
- `POST /api/v1/open-clients/{id}/reset-degrade`：重置降级
- `GET /api/v1/open-logs`：调用日志，可按调用方、结果、错误码、数据集、指标、Request ID 检索
- `GET /api/v1/open-monitor/summary`：今日调用量、成功率、耗时、限流/并发/降级统计
- `GET /api/v1/open-monitor/clients`：调用方今日调用情况
- `GET /api/v1/open-monitor/timeline`：近 N 小时调用趋势
- `GET /api/v1/open-api/catalog`：完整接口文档目录，返回接口数量、每个接口的请求 Headers、路径/查询/请求体参数、返回字段、请求/返回示例和错误码；前端“对外服务 → 接口文档”页面消费该接口。

## 接口

### 1. 已发布数据集列表

`GET /open-api/datasets`

可选参数：`domain_code=mkt` / `domain_code=svc`

返回已发布数据集的编码、名称、业务主题、版本、最新版本号、发布时间、质量状态、指标数量等。

### 2. 数据集详情

`GET /open-api/datasets/{dataset_code}`

返回：

- 数据集基础信息、最新版本号、快照哈希；
- 模型资产清单；
- 指标清单，包含指标定义、公式、计算方式、过滤条件、分母配置等。

### 3. 指标可预览字段

`GET /open-api/datasets/{dataset_code}/indicators/{indicator_code}/fields`

返回该指标来源资产的全部字段及类型，驾驶舱用它选择维度字段。

### 4. 指标数据预览

`POST /open-api/datasets/{dataset_code}/indicators/{indicator_code}/preview`

请求体：

```json
{
  "dimensions": [
    { "column_name": "statistic_month" }
  ],
  "limit": 20
}
```

时间维度示例：

```json
{
  "dimensions": [
    { "column_name": "ds", "time_grain": "MONTH" }
  ],
  "limit": 20
}
```

`limit` 最大 100。

## 调用示例

```bash
curl -H "X-API-Key: <OPEN_API_TOKEN>" ^
  "http://127.0.0.1:8000/open-api/datasets"
```

```bash
curl -X POST ^
  -H "X-API-Key: <OPEN_API_TOKEN>" ^
  -H "Content-Type: application/json" ^
  -d "{\"dimensions\":[{\"column_name\":\"statistic_month\"}],\"limit\":5}" ^
  "http://127.0.0.1:8000/open-api/datasets/DS-MKT-001/indicators/BM03010/preview"
```

返回示例：

```json
{
  "dataset_code": "DS-MKT-001",
  "dataset_version": "V0.2",
  "indicator_code": "BM03010",
  "indicator_name": "平均售水单价",
  "unit": "元/m³",
  "hint": "SUM(water_amount)/SUM(billed_volume) 按 statistic_month",
  "columns": ["statistic_month", "value"],
  "rows": [["202601", "4.6953773028884497"]],
  "generated_at": "2026-12-23T17:20:00"
}
```

## 当前限制

- 一次只预览一个指标；
- 维度字段来自指标来源资产，不能跨资产选择；
- 暂未提供多指标批量接口和结果缓存；
- 返回的是实时聚合结果，不是已物化的 ADS 表；
- 调用日志当前完整记录请求元数据与请求参数摘要，不保存完整响应数据；
- 限流、并发和自动降级状态为单进程内存实现，尚未接入 Redis。
