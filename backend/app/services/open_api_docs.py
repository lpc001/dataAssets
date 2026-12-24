from app.schemas.open_api import (
    OpenApiEndpointDoc,
    OpenApiErrorDoc,
    OpenApiFieldDoc,
    OpenApiParamDoc,
)


def _common_headers(content_type: bool = False) -> list[OpenApiParamDoc]:
    rows = [
        OpenApiParamDoc(
            name="X-API-Key",
            location="header",
            required=False,
            type="string",
            description="调用方 API Key，与 Authorization 二选一，推荐使用",
            example="wjc_xxxxxxxx",
        ),
        OpenApiParamDoc(
            name="Authorization",
            location="header",
            required=False,
            type="string",
            description="Bearer 形式，值为 Bearer <API Key>，与 X-API-Key 二选一",
            example="Bearer wjc_xxxxxxxx",
        ),
        OpenApiParamDoc(
            name="X-Request-Id",
            location="header",
            required=False,
            type="string",
            description="调用方自定义请求追踪 ID；不传时服务端自动生成；响应头会返回实际使用值",
            example="demo-20261224-001",
        ),
    ]
    if content_type:
        rows.append(
            OpenApiParamDoc(
                name="Content-Type",
                location="header",
                required=True,
                type="string",
                description="JSON 请求体必须为 application/json",
                example="application/json",
            )
        )
    return rows


def _dataset_fields() -> list[OpenApiFieldDoc]:
    return [
        OpenApiFieldDoc(name="dataset_code", type="string", description="数据集编码"),
        OpenApiFieldDoc(name="dataset_name", type="string", description="数据集名称"),
        OpenApiFieldDoc(name="domain_code", type="string | null", description="业务域编码"),
        OpenApiFieldDoc(name="business_theme", type="string | null", description="业务主题"),
        OpenApiFieldDoc(name="business_goal", type="string | null", description="业务目标"),
        OpenApiFieldDoc(name="description", type="string | null", description="数据集说明"),
        OpenApiFieldDoc(name="grain", type="string | null", description="数据粒度说明"),
        OpenApiFieldDoc(name="version", type="string", description="当前发布版本"),
        OpenApiFieldDoc(name="latest_version_no", type="number | null", description="最新版本号"),
        OpenApiFieldDoc(name="latest_version_label", type="string | null", description="最新版本标签"),
        OpenApiFieldDoc(name="published_at", type="datetime | null", description="发布时间"),
        OpenApiFieldDoc(name="quality_status", type="string | null", description="质量状态"),
        OpenApiFieldDoc(name="quality_evidence", type="string | null", description="质量证据"),
        OpenApiFieldDoc(name="source_model_version", type="string | null", description="来源模型版本"),
        OpenApiFieldDoc(name="application_pages", type="string | null", description="应用页面说明"),
        OpenApiFieldDoc(name="owner_name", type="string | null", description="数据集责任人"),
        OpenApiFieldDoc(name="asset_count", type="number", description="模型资产数量"),
        OpenApiFieldDoc(name="indicator_count", type="number", description="指标数量"),
    ]


def _base_errors() -> list[OpenApiErrorDoc]:
    return [
        OpenApiErrorDoc(status=401, code="UNAUTHORIZED", description="缺少令牌或令牌无效"),
        OpenApiErrorDoc(status=403, code="CLIENT_DISABLED", description="调用方已停用"),
        OpenApiErrorDoc(status=429, code="RATE_LIMITED", description="超过每分钟请求上限"),
        OpenApiErrorDoc(status=429, code="CONCURRENCY_LIMITED", description="超过并发请求上限"),
    ]


def _not_found_errors() -> list[OpenApiErrorDoc]:
    return [
        *_base_errors(),
        OpenApiErrorDoc(status=403, code="FORBIDDEN", description="调用方未授权访问该数据集"),
        OpenApiErrorDoc(status=404, code="NOT_FOUND", description="已发布数据集、指标或字段不存在"),
    ]


def build_open_api_docs() -> list[OpenApiEndpointDoc]:
    return [
        OpenApiEndpointDoc(
            id="datasets-list",
            method="GET",
            path="/datasets",
            title="已发布数据集列表",
            description="返回当前调用方有权访问的已发布数据集列表。调用方只能看到已授权的数据集；内置调用方默认可见全部已发布数据集。",
            response_type="OpenDatasetOut[]",
            headers=_common_headers(),
            query_params=[
                OpenApiParamDoc(
                    name="domain_code",
                    location="query",
                    required=False,
                    type="string",
                    description="按业务域编码过滤，例如 mkt、svc",
                    example="mkt",
                )
            ],
            request_example=None,
            response_fields=_dataset_fields(),
            response_example="""[
  {
    "dataset_code": "DS-MKT-001",
    "dataset_name": "营销计收回款主题数据集",
    "domain_code": "mkt",
    "business_theme": "营销计收回款",
    "version": "V0.2",
    "latest_version_no": 2,
    "latest_version_label": "V0.2",
    "quality_status": "Mock验证通过",
    "asset_count": 26,
    "indicator_count": 16
  }
]""",
            error_codes=_base_errors(),
            notes=[
                "只返回状态为 PUBLISHED 的数据集。",
                "只返回调用方已授权的数据集，未授权数据集不会出现在列表中。",
                "可用 domain_code 过滤业务域，不传则返回全部已授权数据集。",
            ],
        ),
        OpenApiEndpointDoc(
            id="dataset-detail",
            method="GET",
            path="/datasets/{dataset_code}",
            title="数据集详情",
            description="返回指定已发布数据集的完整元数据，包括模型资产清单、指标清单、指标公式、快照哈希等。",
            response_type="OpenDatasetDetail",
            headers=_common_headers(),
            path_params=[
                OpenApiParamDoc(
                    name="dataset_code",
                    location="path",
                    required=True,
                    type="string",
                    description="数据集编码",
                    example="DS-MKT-001",
                )
            ],
            response_fields=[
                *_dataset_fields(),
                OpenApiFieldDoc(name="assets", type="array", description="数据模型资产清单"),
                OpenApiFieldDoc(name="assets[].asset_code", type="string | null", description="资产编码"),
                OpenApiFieldDoc(name="assets[].asset_name", type="string", description="资产名称"),
                OpenApiFieldDoc(name="assets[].table_name", type="string | null", description="物理表名"),
                OpenApiFieldDoc(name="assets[].group_type", type="string | null", description="资产分组类型"),
                OpenApiFieldDoc(name="assets[].domain_code", type="string | null", description="业务域编码"),
                OpenApiFieldDoc(name="indicators", type="array", description="数据集指标清单"),
                OpenApiFieldDoc(name="indicators[].indicator_code", type="string", description="指标编码"),
                OpenApiFieldDoc(name="indicators[].indicator_name", type="string", description="指标名称"),
                OpenApiFieldDoc(name="indicators[].indicator_def", type="string | null", description="指标定义"),
                OpenApiFieldDoc(name="indicators[].formula", type="string | null", description="指标公式"),
                OpenApiFieldDoc(name="indicators[].unit", type="string | null", description="计量单位"),
                OpenApiFieldDoc(name="indicators[].cycle", type="string | null", description="统计周期"),
                OpenApiFieldDoc(name="indicators[].calc_type", type="string", description="计算类型：SIMPLE / RATIO / SHARE"),
                OpenApiFieldDoc(name="indicators[].theme", type="string | null", description="指标主题"),
                OpenApiFieldDoc(name="indicators[].domain_code", type="string | null", description="业务域编码"),
                OpenApiFieldDoc(name="indicators[].status", type="string | null", description="指标状态"),
                OpenApiFieldDoc(name="indicators[].source_filter", type="string | null", description="分子过滤条件"),
                OpenApiFieldDoc(name="indicators[].denominator_aggregation", type="string | null", description="分母聚合方式"),
                OpenApiFieldDoc(name="indicators[].denominator_filter", type="string | null", description="分母过滤条件"),
                OpenApiFieldDoc(name="indicators[].ratio_divisor", type="number | null", description="比率换算除数"),
                OpenApiFieldDoc(name="snapshot_hash", type="string | null", description="发布快照 SHA-256"),
            ],
            response_example="""{
  "dataset_code": "DS-MKT-001",
  "dataset_name": "营销计收回款主题数据集",
  "version": "V0.2",
  "latest_version_no": 2,
  "assets": [
    {
      "asset_code": "AST_MKT_REV",
      "asset_name": "水司月营收汇总",
      "table_name": "dws_mkt_revenue_month",
      "group_type": "DWS",
      "domain_code": "mkt"
    }
  ],
  "indicators": [
    {
      "indicator_code": "BM03010",
      "indicator_name": "平均售水单价",
      "formula": "SUM(water_amount)/SUM(billed_volume)",
      "unit": "元/m³",
      "calc_type": "RATIO"
    }
  ],
  "snapshot_hash": "发布快照哈希"
}""",
            error_codes=_not_found_errors(),
            notes=[
                "只返回状态为 PUBLISHED 的数据集。",
                "调用方未授权访问该数据集时返回 403 FORBIDDEN。",
                "assets 和 indicators 是数组，适合用于构建应用侧的数据目录。",
            ],
        ),
        OpenApiEndpointDoc(
            id="indicator-fields",
            method="GET",
            path="/datasets/{dataset_code}/indicators/{indicator_code}/fields",
            title="指标可预览字段",
            description="返回指定指标来源资产的全部字段和字段类型，供调用方选择组合维度。",
            response_type="OpenPreviewFieldsOut",
            headers=_common_headers(),
            path_params=[
                OpenApiParamDoc(
                    name="dataset_code",
                    location="path",
                    required=True,
                    type="string",
                    description="数据集编码",
                    example="DS-MKT-001",
                ),
                OpenApiParamDoc(
                    name="indicator_code",
                    location="path",
                    required=True,
                    type="string",
                    description="指标编码，必须属于该数据集",
                    example="BM03010",
                ),
            ],
            response_fields=[
                OpenApiFieldDoc(name="dataset_code", type="string", description="数据集编码"),
                OpenApiFieldDoc(name="indicator_code", type="string", description="指标编码"),
                OpenApiFieldDoc(name="indicator_name", type="string", description="指标名称"),
                OpenApiFieldDoc(name="unit", type="string | null", description="计量单位"),
                OpenApiFieldDoc(name="source_table", type="string", description="指标来源物理表"),
                OpenApiFieldDoc(name="source_column", type="string", description="指标来源字段"),
                OpenApiFieldDoc(name="fields", type="array", description="可预览字段清单"),
                OpenApiFieldDoc(name="fields[].column_name", type="string", description="字段名，预览时用于 dimensions[].column_name"),
                OpenApiFieldDoc(name="fields[].business_name", type="string | null", description="字段业务名称"),
                OpenApiFieldDoc(name="fields[].data_type", type="string | null", description="数据库字段类型"),
                OpenApiFieldDoc(name="fields[].dimension_type", type="string", description="TIME 时间维度 / CATEGORY 分类维度"),
            ],
            response_example="""{
  "dataset_code": "DS-MKT-001",
  "indicator_code": "BM03010",
  "indicator_name": "平均售水单价",
  "unit": "元/m³",
  "source_table": "dws_mkt_revenue_month",
  "source_column": "water_amount",
  "fields": [
    {
      "column_name": "statistic_month",
      "business_name": "统计月份",
      "data_type": "varchar(6)",
      "dimension_type": "CATEGORY"
    }
  ]
}""",
            error_codes=[
                *_not_found_errors(),
                OpenApiErrorDoc(status=400, code="BAD_REQUEST", description="指标未挂载来源字段，或来源字段无效"),
            ],
            notes=[
                "时间维度字段在预览接口中必须同时传入 time_grain。",
                "时间粒度支持 YEAR、QUARTER、MONTH、DAY。",
                "维度只能从该指标来源资产自身的字段中选择，不能跨资产组合。",
            ],
        ),
        OpenApiEndpointDoc(
            id="indicator-preview",
            method="POST",
            path="/datasets/{dataset_code}/indicators/{indicator_code}/preview",
            title="指标数据预览",
            description="按指定维度实时聚合指定指标的数据，返回列定义和数据行。一次只预览一个指标。",
            response_type="OpenPreviewOut",
            headers=_common_headers(content_type=True),
            path_params=[
                OpenApiParamDoc(
                    name="dataset_code",
                    location="path",
                    required=True,
                    type="string",
                    description="数据集编码",
                    example="DS-MKT-001",
                ),
                OpenApiParamDoc(
                    name="indicator_code",
                    location="path",
                    required=True,
                    type="string",
                    description="指标编码，必须属于该数据集",
                    example="BM03010",
                ),
            ],
            body_fields=[
                OpenApiParamDoc(
                    name="dimensions",
                    location="body",
                    required=False,
                    type="array<object>",
                    description="分组维度数组，可不传；不传时返回指标单行汇总值",
                ),
                OpenApiParamDoc(
                    name="dimensions[].column_name",
                    location="body",
                    required=True,
                    type="string",
                    description="字段名，必须来自 fields 接口返回的 column_name",
                    example="statistic_month",
                ),
                OpenApiParamDoc(
                    name="dimensions[].time_grain",
                    location="body",
                    required=False,
                    type="string",
                    description="时间字段必填：YEAR / QUARTER / MONTH / DAY",
                    example="MONTH",
                ),
                OpenApiParamDoc(
                    name="limit",
                    location="body",
                    required=False,
                    type="number",
                    description="返回行数上限，范围 1-100，默认 20",
                    example="20",
                ),
            ],
            request_example="""{
  "dimensions": [
    { "column_name": "statistic_month" }
  ],
  "limit": 20
}""",
            response_fields=[
                OpenApiFieldDoc(name="dataset_code", type="string", description="数据集编码"),
                OpenApiFieldDoc(name="dataset_version", type="string", description="数据集发布版本，例如 V0.2"),
                OpenApiFieldDoc(name="indicator_code", type="string", description="指标编码"),
                OpenApiFieldDoc(name="indicator_name", type="string", description="指标名称"),
                OpenApiFieldDoc(name="unit", type="string | null", description="计量单位"),
                OpenApiFieldDoc(name="hint", type="string", description="计算说明/公式与分组提示"),
                OpenApiFieldDoc(name="columns", type="array<string>", description="结果列名，维度列在前，指标值列固定为 value"),
                OpenApiFieldDoc(name="rows", type="array<array>", description="结果行，列顺序与 columns 一致"),
                OpenApiFieldDoc(name="generated_at", type="datetime", description="本次预览生成时间"),
            ],
            response_example="""{
  "dataset_code": "DS-MKT-001",
  "dataset_version": "V0.2",
  "indicator_code": "BM03010",
  "indicator_name": "平均售水单价",
  "unit": "元/m³",
  "hint": "SUM(water_amount)/SUM(billed_volume) 按 statistic_month",
  "columns": ["statistic_month", "value"],
  "rows": [
    ["202601", "4.6953773028884497"]
  ],
  "generated_at": "2026-12-24T10:00:00"
}""",
            error_codes=[
                *_not_found_errors(),
                OpenApiErrorDoc(status=400, code="BAD_REQUEST", description="指标缺少分母、维度字段不存在、时间维度未提供 time_grain、limit 越界等"),
                OpenApiErrorDoc(status=502, code="UPSTREAM_ERROR", description="查询 water_dw 实时预览失败"),
                OpenApiErrorDoc(status=503, code="AUTO_DEGRADED", description="调用方处于自动降级状态，预览接口被暂时拦截"),
            ],
            notes=[
                "请求体为 JSON，必须设置 Content-Type: application/json。",
                "dimensions 可选；不传时返回该指标的单行汇总结果。",
                "limit 范围 1-100。",
                "时间维度字段必须携带 time_grain，且只支持 YEAR、QUARTER、MONTH、DAY。",
                "一次只支持一个指标；返回的是 water_dw 实时聚合结果，不是预先物化表。",
                "调用方处于自动降级期时，本接口返回 503 AUTO_DEGRADED；轻量元数据接口不受影响。",
            ],
        ),
    ]
