# 发布数据集开放接口（P2-1）

面向驾驶舱等应用提供的只读接口，只能读取状态为 `PUBLISHED` 的数据集，不提供任何修改、发布、删除能力。

## 基础信息

- 基础地址：`http://127.0.0.1:8000/open-api`
- 鉴权方式：请求头 `X-API-Key: <token>`，或 `Authorization: Bearer <token>`
- Token 配置：后端 `.env` 的 `OPEN_API_TOKEN`
- 已开启 CORS，本地网页或驾驶舱可直接跨域调用
- 数据预览实时查询 `water_dw.cdm`，返回结果中带数据集版本号
- 预览仅支持指标来源资产自身的字段作为维度；时间字段必须提供 `time_grain`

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
- 返回的是实时聚合结果，不是已物化的 ADS 表。
