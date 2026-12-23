"""从 water_dw.cdm 导入标准模型基线中的口径、指标，并生成第一批主题数据集。

用法（在 backend 目录）：
    PYTHONPATH=. python scripts/seed_dataset_baseline.py

说明：本脚本只用于内部基线导入；正式客户化时按实施适配层完成源系统映射。
"""
from __future__ import annotations

import os
import re
from datetime import datetime

from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import Base, engine
from app.models.asset import Asset
from app.models.asset_column import AssetColumn
from app.models.dataset import Dataset, DatasetAsset, DatasetIndicator
from app.models.indicator import Indicator
from app.models.resource_table import ResourceTable

DOMAIN_BY_THEME = {"客户与营销": "mkt", "客户服务": "svc"}
RATIO_OVERRIDES = {
    "BM03001": {"table": "dwd_mkt_reading_task", "numerator_column": "valid_meter_count", "denominator_column": "plan_meter_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM03008": {"table": "dws_mkt_revenue_month", "numerator_column": "received_amount", "denominator_column": "receivable_amount", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM03010": {"table": "dws_mkt_revenue_month", "numerator_column": "water_amount", "denominator_column": "billed_volume", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM06004": {"table": "dws_svc_service_month", "numerator_column": "on_promise_count", "denominator_column": "request_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM06006": {"table": "dws_svc_service_month", "numerator_column": "finish_count", "denominator_column": "request_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM06007": {"table": "dws_svc_service_month", "numerator_column": "self_service_count", "denominator_column": "request_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM06010": {"table": "dws_svc_service_month", "numerator_column": "complaint_count", "denominator_column": "request_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM07002": {"table": "dws_svc_hotline_day", "numerator_column": "answer_count", "denominator_column": "come_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM07004": {"table": "dws_svc_hotline_day", "numerator_column": "wait_duration_sum", "denominator_column": "come_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "BM07006": {"table": "dws_svc_hotline_day", "numerator_column": "talk_duration_sum", "denominator_column": "answer_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "WO01003": {"table": "dws_svc_work_order_month", "numerator_column": "finish_count", "denominator_column": "work_order_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "WO01009": {"table": "dws_svc_work_order_month", "numerator_column": "on_time_count", "denominator_column": "work_order_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
    "WO01010": {"table": "dws_svc_work_order_month", "numerator_column": "not_on_time_count", "denominator_column": "work_order_count", "aggregation": "SUM", "denominator_aggregation": "SUM"},
}
ADVANCED_OVERRIDES = {
    "BM02010": {"calc_type": "RATIO", "table": "dwd_mkt_installation_order", "numerator_column": "install_meter_count", "aggregation": "SUM", "source_filter": "construct_finish_date <= plan_finish_date", "denominator_column": "install_meter_count", "denominator_aggregation": "SUM", "formula": "SUM(install_meter_count WHERE construct_finish_date <= plan_finish_date)/SUM(install_meter_count)"},
    "BM03002": {"calc_type": "SIMPLE", "table": "dwd_mkt_billing", "numerator_column": "billed_volume", "aggregation": "SUM", "source_filter": "bill_status = '已结清'", "formula": "SUM(billed_volume WHERE bill_status = '已结清')"},
    "BM05004": {"calc_type": "RATIO", "table": "dwd_mkt_installation_order", "numerator_column": "installation_order_id", "aggregation": "COUNT", "source_filter": "construct_finish_date <= plan_finish_date", "denominator_column": "installation_order_id", "denominator_aggregation": "COUNT", "formula": "COUNT(installation_order_id WHERE construct_finish_date <= plan_finish_date)/COUNT(installation_order_id)"},
    "BM06003": {"calc_type": "RATIO", "table": "dws_svc_service_month", "numerator_column": "response_duration_sum", "aggregation": "SUM", "denominator_column": "request_count", "denominator_aggregation": "SUM", "ratio_divisor": 60, "formula": "SUM(response_duration_sum)/SUM(request_count)/60"},
    "BM06009": {"calc_type": "RATIO", "table": "dwd_svc_visit_back", "numerator_column": "visit_back_id", "aggregation": "COUNT", "source_filter": "satisfaction = '满意'", "denominator_column": "visit_back_id", "denominator_aggregation": "COUNT", "formula": "COUNT(visit_back_id WHERE satisfaction = '满意')/COUNT(visit_back_id)"},
    "BM07008": {"calc_type": "RATIO", "table": "dwd_svc_hotline_call", "numerator_column": "call_id", "aggregation": "COUNT", "source_filter": "call_status = '接通'", "denominator_column": "seat_person_code", "denominator_aggregation": "COUNT_DISTINCT", "formula": "COUNT(call_id WHERE call_status = '接通')/COUNT(DISTINCT seat_person_code)"},
    "BM07010": {"calc_type": "RATIO", "table": "dwd_svc_visit_back", "numerator_column": "visit_back_id", "aggregation": "COUNT", "source_filter": "satisfaction = '满意'", "denominator_column": "visit_back_id", "denominator_aggregation": "COUNT", "formula": "COUNT(visit_back_id WHERE satisfaction = '满意')/COUNT(visit_back_id)"},
    "WO01004": {"calc_type": "RATIO", "table": "dwd_svc_work_order", "numerator_column": "work_order_id", "aggregation": "COUNT", "source_filter": "accept_time is not null", "denominator_column": "work_order_id", "denominator_aggregation": "COUNT", "formula": "COUNT(work_order_id WHERE accept_time is not null)/COUNT(work_order_id)"},
    "WO01005": {"calc_type": "SIMPLE", "table": "dwd_svc_work_order", "numerator_column": "work_order_id", "aggregation": "COUNT", "source_filter": "work_order_status in ('待受理','处理中','待回访')", "formula": "COUNT(work_order_id WHERE work_order_status in ('待受理','处理中','待回访'))"},
    "WO01006": {"calc_type": "RATIO", "table": "dwd_svc_work_order", "numerator_column": "work_order_id", "aggregation": "COUNT", "source_filter": "work_order_status in ('待受理','处理中','待回访')", "denominator_column": "work_order_id", "denominator_aggregation": "COUNT", "formula": "COUNT(work_order_id WHERE work_order_status in ('待受理','处理中','待回访'))/COUNT(work_order_id)"},
    "WO01011": {"calc_type": "RATIO", "table": "dws_svc_work_order_month", "numerator_column": "handle_duration_sum", "aggregation": "SUM", "denominator_column": "finish_count", "denominator_aggregation": "SUM", "ratio_divisor": 60, "formula": "SUM(handle_duration_sum)/SUM(finish_count)/60"},
    "WO01013": {"calc_type": "RATIO", "table": "dws_svc_work_order_month", "numerator_column": "response_duration_sum", "aggregation": "SUM", "denominator_column": "work_order_count", "denominator_aggregation": "SUM", "ratio_divisor": 60, "formula": "SUM(response_duration_sum)/SUM(work_order_count)/60"},
    "WO01015": {"calc_type": "SHARE", "table": "dwd_svc_work_order", "numerator_column": "work_order_id", "aggregation": "COUNT", "formula": "COUNT(work_order_id) / TOTAL"},
    "WO01016": {"calc_type": "SIMPLE", "table": "dwd_svc_work_order", "numerator_column": "work_order_id", "aggregation": "COUNT", "source_filter": "response_duration <= 60", "formula": "COUNT(work_order_id WHERE response_duration <= 60)"},
}
PENDING_CODES = set()
AGG_OVERRIDES = {"BM06001": "SUM", "BM07001": "SUM", "WO01001": "SUM"}
CYCLE_MAP = {"月度": "月", "日度": "日", "年度": "年", "季度": "季"}
UNIT_MAP = {"m3": "m³", "元/m3": "元/m³"}
SHARED_DIM_TABLES = {
    "dim_bank",
    "dim_biz_area",
    "dim_cust",
    "dim_date",
    "dim_meter",
    "dim_meter_book",
    "dim_nonres_quota",
    "dim_org",
    "dim_person",
    "dim_price_catalog",
    "dim_region",
    "dim_resi_tariff",
}
def _water_dw_url():
    override = os.getenv("WATER_DW_URL")
    if override:
        return override
    url = make_url(settings.DATABASE_URL)
    if not url.drivername.startswith("postgresql"):
        raise RuntimeError("当前 DATABASE_URL 不是 PostgreSQL，请设置 WATER_DW_URL 后再运行")
    return url.set(database="water_dw")


def _infer_aggregation(formula: str | None, unit: str | None, indicator_type: str | None) -> str:
    f = (formula or "").upper()
    if "COUNT(DISTINCT" in f:
        return "COUNT_DISTINCT"
    if "COUNT(" in f:
        return "COUNT"
    if "AVG(" in f:
        return "AVG"
    if "MAX(" in f:
        return "MAX"
    if "MIN(" in f:
        return "MIN"
    if indicator_type == "衍生" and any(x in (unit or "") for x in ["%", "元/m3", "小时", "分钟", "秒"]):
        return "AVG"
    return "SUM"


def _resolve_source_column(source_field: str | None, formula: str | None, assets_by_table, columns_by_asset):
    """尽量把 dim_indicator.source_table_field 映射到平台的资产字段。"""
    sf = source_field or ""
    tables = re.findall(r"\b(?:dim|dwd|dws)_[a-z0-9_]+\b", sf)
    for table in tables:
        asset = assets_by_table.get(table)
        if asset is None:
            continue
        cols = columns_by_asset.get(asset.id, [])
        if not cols:
            return asset, None
        candidates = []
        # table.column / table(column) 写法优先
        after_dot = re.search(r"\." + r"([a-z_][a-z0-9_]*)", sf)
        if after_dot:
            candidates.append(after_dot.group(1))
        paren = re.search(r"\(" + r"([a-z_][a-z0-9_]*)", sf)
        if paren:
            candidates.append(paren.group(1))
        # 从公式里找字段名
        for col in cols:
            if re.search(r"(?<![a-zA-Z0-9_])" + re.escape(col.column_name) + r"(?![a-zA-Z0-9_])", formula or ""):
                candidates.append(col.column_name)
        # 再从源字段里找字段名
        for col in cols:
            if re.search(r"(?<![a-zA-Z0-9_])" + re.escape(col.column_name) + r"(?![a-zA-Z0-9_])", sf):
                candidates.append(col.column_name)
        chosen = None
        by_name = {c.column_name: c for c in cols}
        for name in candidates:
            if name in by_name:
                chosen = by_name[name]
                break
        if chosen is None:
            # 数值字段优先作为兜底
            for c in cols:
                if c.column_name in {"billed_volume", "received_amount", "receivable_amount", "bill_amount", "account_no"}:
                    chosen = c
                    break
        return asset, chosen
    return None, None


def _upsert_indicators(db: Session, rows: list[dict], assets_by_table, columns_by_asset) -> list[Indicator]:
    now = datetime.now()
    result: list[Indicator] = []
    for row in rows:
        code = row["indicator_code"]
        indicators_theme = row.get("theme") or ""
        domain = DOMAIN_BY_THEME.get(indicators_theme)
        if domain is None:
            domain = "mkt" if code.startswith(("BM01", "BM02", "BM03", "BM04", "BM05")) else "svc" if code.startswith(("BM06", "BM07", "WO01")) else None
        asset, column = _resolve_source_column(row.get("source_table_field"), row.get("formula"), assets_by_table, columns_by_asset)
        calc_type = "SIMPLE"
        denominator_column = None
        denominator_aggregation = None
        formula_value = row.get("formula")
        aggregation_value = _infer_aggregation(row.get("formula"), row.get("unit"), row.get("indicator_type"))
        source_filter_value = None
        denominator_filter_value = None
        ratio_divisor_value = 1.0
        formula_custom = False
        ratio = RATIO_OVERRIDES.get(code)
        if ratio:
            ratio_asset = assets_by_table.get(ratio["table"]) or asset
            if ratio_asset is not None:
                by_name = {c.column_name: c for c in columns_by_asset.get(ratio_asset.id, [])}
                numerator = by_name.get(ratio["numerator_column"])
                denominator = by_name.get(ratio["denominator_column"])
                if numerator is not None and denominator is not None:
                    asset = ratio_asset
                    column = numerator
                    denominator_column = denominator
                    denominator_aggregation = ratio["denominator_aggregation"]
                    calc_type = "RATIO"
                    aggregation_value = ratio["aggregation"]
                    formula_value = (
                        f"{ratio['aggregation']}({ratio['numerator_column']})"
                        f"/{ratio['denominator_aggregation']}({ratio['denominator_column']})"
                    )
        advanced = ADVANCED_OVERRIDES.get(code)
        if advanced:
            adv_asset = assets_by_table.get(advanced["table"]) or asset
            if adv_asset is not None:
                by_name = {c.column_name: c for c in columns_by_asset.get(adv_asset.id, [])}
                numerator = by_name.get(advanced["numerator_column"])
                denominator = (
                    by_name.get(advanced["denominator_column"])
                    if advanced.get("denominator_column")
                    else None
                )
                if numerator is not None and (not advanced.get("denominator_column") or denominator is not None):
                    asset = adv_asset
                    column = numerator
                    calc_type = advanced["calc_type"]
                    aggregation_value = advanced["aggregation"]
                    source_filter_value = advanced.get("source_filter")
                    denominator_column = denominator if calc_type == "RATIO" else None
                    denominator_aggregation = (
                        advanced.get("denominator_aggregation") if calc_type == "RATIO" else None
                    )
                    denominator_filter_value = (
                        advanced.get("denominator_filter") if calc_type == "RATIO" else None
                    )
                    ratio_divisor_value = advanced.get("ratio_divisor", 1.0)
                    formula_value = advanced["formula"]
                    formula_custom = True
        if code in PENDING_CODES:
            column = None
            calc_type = "SIMPLE"
            denominator_column = None
            denominator_aggregation = None
        if code in AGG_OVERRIDES:
            aggregation_value = AGG_OVERRIDES[code]
        if not formula_custom and calc_type == "SIMPLE" and column is not None:
            if aggregation_value == "COUNT_DISTINCT":
                formula_value = f"COUNT(DISTINCT {column.column_name})"
            else:
                formula_value = f"{aggregation_value}({column.column_name})"
        obj = db.scalar(select(Indicator).where(Indicator.indicator_code == code))
        if obj is None:
            obj = Indicator(
                indicator_code=code,
                indicator_name=row.get("indicator_name") or code,
                indicator_def=row.get("indicator_def"),
                formula=row.get("formula"),
                aggregation="SUM",
                status="DRAFT",
                source_type="IMPORT",
                owner_name="水务加",
                created_at=now,
                updated_at=now,
            )
            db.add(obj)
        obj.indicator_name = row.get("indicator_name") or code
        obj.indicator_def = row.get("indicator_def")
        obj.formula = formula_value
        obj.domain_code = domain
        obj.theme = row.get("theme")
        obj.indicator_level = row.get("indicator_level")
        obj.indicator_type = row.get("indicator_type")
        obj.unit = UNIT_MAP.get(row.get("unit") or "", row.get("unit"))
        obj.cycle = CYCLE_MAP.get(row.get("cycle") or "", (row.get("cycle") or "").replace("度", "") or None)
        obj.aggregation = aggregation_value
        obj.calc_type = calc_type
        obj.source_asset_column_id = column.id if column is not None else None
        obj.denominator_asset_column_id = denominator_column.id if denominator_column is not None else None
        obj.denominator_aggregation = denominator_aggregation
        obj.source_filter = source_filter_value
        obj.denominator_filter = denominator_filter_value
        obj.ratio_divisor = ratio_divisor_value
        obj.updated_at = now
        db.flush()
        result.append(obj)
    return result


def _upsert_dataset(db: Session, data: dict, asset_ids: list[int], indicator_ids: list[int]) -> Dataset:
    now = datetime.now()
    ds = db.scalar(select(Dataset).where(Dataset.dataset_code == data["dataset_code"]))
    if ds is None:
        ds = Dataset(dataset_code=data["dataset_code"], status="DRAFT", created_at=now, updated_at=now)
        db.add(ds)
    for key, value in data.items():
        setattr(ds, key, value)
    ds.updated_at = now
    db.flush()

    db.execute(delete(DatasetAsset).where(DatasetAsset.dataset_id == ds.id))
    db.execute(delete(DatasetIndicator).where(DatasetIndicator.dataset_id == ds.id))
    for idx, asset_id in enumerate(asset_ids):
        db.add(DatasetAsset(dataset_id=ds.id, asset_id=asset_id, sort=idx))
    for idx, indicator_id in enumerate(indicator_ids):
        db.add(DatasetIndicator(dataset_id=ds.id, indicator_id=indicator_id, sort=idx))
    db.flush()
    return ds


def main() -> None:
    Base.metadata.create_all(bind=engine)
    dw_engine = create_engine(_water_dw_url(), pool_pre_ping=True)
    with dw_engine.connect() as conn:
        indicator_rows = [dict(r._mapping) for r in conn.execute(text("select * from cdm.dim_indicator order by indicator_code")).all()]

    with Session(engine) as db:
        # 资产映射：表名 -> 资产；资产 -> 字段
        assets = db.scalars(select(Asset).where(Asset.status == "PUBLISHED")).all()
        asset_by_table = {}
        for asset in assets:
            res = db.get(ResourceTable, asset.resource_table_id)
            if res is not None:
                asset_by_table[res.table_name] = asset
        columns_by_asset: dict[int, list[AssetColumn]] = {}
        for col in db.scalars(select(AssetColumn).order_by(AssetColumn.asset_id, AssetColumn.ordinal)).all():
            columns_by_asset.setdefault(col.asset_id, []).append(col)

        indicators = _upsert_indicators(db, indicator_rows, asset_by_table, columns_by_asset)
        db.commit()

        # 数据集一：营销计收回款
        mkt_assets = [
            a for t, a in asset_by_table.items()
            if (t in SHARED_DIM_TABLES) or (a.group_type == "DOMAIN" and a.domain_code == "mkt")
        ]
        mkt_asset_ids = [a.id for a in mkt_assets]
        mkt_indicator_ids = [i.id for i in indicators if i.domain_code == "mkt"]
        ds1 = _upsert_dataset(
            db,
            {
                "dataset_code": "DS-MKT-001",
                "dataset_name": "营销计收回款主题数据集",
                "domain_code": "mkt",
                "business_theme": "营销计收回款",
                "business_goal": "支撑集团、水司和一线围绕售水量、应收、实收、水费回收率、欠费与催缴开展经营分析和闭环管理。",
                "description": "基于客户与营销域标准模型及共享维度，按业务主题组装的高质量数据集；当前为内部基线 V0.1，使用 Mock 数据验证。",
                "grain": "明细：账单/缴费/欠费/抄表/表务/报装等；汇总：水司/月、客户/月、水司/用水性质/月。",
                "version": "V0.1",
                "quality_status": "Mock验证通过",
                "quality_evidence": "营销域 Mock 数据 6 组 37 项自动化检查全部通过；16 项指标完成端到端对照。已知问题：BM01001 在册用户数口径待业务确认。",
                "source_model_version": "标准模型基线 V0.1",
                "application_pages": "智慧水务综合运营驾驶舱：首页、营销管理页、指标目录/明细追溯",
                "owner_name": "水务加",
            },
            mkt_asset_ids,
            mkt_indicator_ids,
        )

        svc_assets = [
            a for t, a in asset_by_table.items()
            if (t in SHARED_DIM_TABLES) or (a.group_type == "DOMAIN" and a.domain_code == "svc")
        ]
        svc_asset_ids = [a.id for a in svc_assets]
        svc_indicator_ids = [i.id for i in indicators if i.domain_code == "svc"]
        ds2 = _upsert_dataset(
            db,
            {
                "dataset_code": "DS-SVC-001",
                "dataset_name": "客户服务主题数据集",
                "domain_code": "svc",
                "business_theme": "客户服务",
                "business_goal": "支撑集团、水司和一线围绕热线来电、服务请求、服务工单、重复投诉和回访满意度开展服务质量分析与督办。",
                "description": "基于客户服务域标准模型及共享维度，按业务主题组装的高质量数据集；当前为内部基线 V0.1，使用 Mock 数据验证。",
                "grain": "明细：热线来电/服务请求/服务工单/回访；汇总：热线日汇总、服务月汇总、工单月汇总。",
                "version": "V0.1",
                "quality_status": "Mock验证通过",
                "quality_evidence": "客户服务域 Mock 数据 6 组 65 项自动化检查全部通过；37 项指标完成端到端对照（27 项 DWS 承载、10 项明细现算）。已知问题：Mock 投诉率约 15.4% 偏高，属样例分布设置。",
                "source_model_version": "标准模型基线 V0.1",
                "application_pages": "智慧水务综合运营驾驶舱：客户服务页、首页服务压力指标",
                "owner_name": "水务加",
            },
            svc_asset_ids,
            svc_indicator_ids,
        )
        db.commit()

        print("导入完成")
        print(f"指标：{len(indicators)} 项（客户与营销 {len(mkt_indicator_ids)}，客户服务 {len(svc_indicator_ids)}）")
        print(f"{ds1.dataset_code} {ds1.dataset_name}: 资产 {len(mkt_asset_ids)}，指标 {len(mkt_indicator_ids)}")
        print(f"{ds2.dataset_code} {ds2.dataset_name}: 资产 {len(svc_asset_ids)}，指标 {len(svc_indicator_ids)}")
    dw_engine.dispose()


if __name__ == "__main__":
    main()
