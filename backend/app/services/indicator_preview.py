"""指标聚合预览：按维度分组统计度量，支持关联资产（LEFT/INNER JOIN）。"""

import re
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import create_engine, text

from app.adapters.postgres import build_url
from app.core.crypto import decrypt_text
from app.models.datasource import DataSource

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
AGG_FUNCS = {
    "SUM": "sum",
    "AVG": "avg",
    "COUNT": "count",
    "COUNT_DISTINCT": "count_distinct",
    "MAX": "max",
    "MIN": "min",
}
GRAIN_UNITS = {"YEAR": "year", "QUARTER": "quarter", "MONTH": "month", "DAY": "day"}
_FILTER_BANNED = re.compile(
    r"(;|--|/\*|\*/|\b(select|union|drop|insert|update|delete|alter|create|truncate|grant|revoke)\b)",
    re.IGNORECASE,
)


def _ident(value: str) -> str:
    if not _IDENT_RE.match(value or ""):
        raise ValueError(f"非法标识符：{value}")
    return f'"{value}"'


def _clean_filter(value: str | None) -> str | None:
    if not value or not value.strip():
        return None
    condition = value.strip()
    if len(condition) > 500:
        raise ValueError("过滤条件过长")
    if _FILTER_BANNED.search(condition):
        raise ValueError("过滤条件包含不允许的内容")
    return condition


def _agg_expr(func: str, column: str, filter_sql: str | None = None) -> str:
    if func == "COUNT_DISTINCT":
        expr = f"count(distinct t0.{_ident(column)})"
    else:
        expr = f"{AGG_FUNCS[func]}(t0.{_ident(column)})"
    if filter_sql:
        expr = f"{expr} filter (where {filter_sql})"
    return expr


def aggregate_preview(
    datasource: DataSource,
    main_schema: str,
    main_table: str,
    measure_column: str | None,
    aggregation: str,
    dimensions: list[dict],
    joins: list[dict] | None = None,
    limit: int = 20,
    denominator_column: str | None = None,
    denominator_aggregation: str = "SUM",
    source_filter: str | None = None,
    denominator_filter: str | None = None,
    ratio_divisor: float = 1.0,
    share: bool = False,
) -> tuple[list[str], list[list]]:
    if aggregation not in AGG_FUNCS:
        raise ValueError("不支持的聚合方式")
    if denominator_column and denominator_aggregation not in AGG_FUNCS:
        raise ValueError("不支持的分母聚合方式")
    if denominator_column and not measure_column:
        raise ValueError("比值指标必须选择分子字段和分母字段")
    if share and not measure_column:
        raise ValueError("分组占比指标必须选择统计字段")
    source_filter = _clean_filter(source_filter)
    denominator_filter = _clean_filter(denominator_filter)
    if ratio_divisor is None:
        ratio_divisor = 1.0
    if float(ratio_divisor) <= 0:
        raise ValueError("换算除数必须大于 0")

    selects: list[str] = []
    group_by: list[str] = []
    for index, dim in enumerate(dimensions, start=1):
        ref = f"{dim['alias']}.{_ident(dim['column'])}"
        alias = _ident(dim.get("name") or dim["column"])
        grain = dim.get("time_grain")
        if grain:
            unit = GRAIN_UNITS.get(grain)
            if not unit:
                raise ValueError("不支持的时间粒度")
            selects.append(f"date_trunc('{unit}', {ref})::date as {alias}")
        else:
            selects.append(f"{ref} as {alias}")
        group_by.append(str(index))

    if share:
        base = _agg_expr(aggregation, measure_column, source_filter)
        expr = f"(({base})::numeric / nullif(sum({base}) over (), 0))"
    elif measure_column and denominator_column:
        numerator = _agg_expr(aggregation, measure_column, source_filter)
        denominator = _agg_expr(
            denominator_aggregation, denominator_column, denominator_filter
        )
        expr = f"(({numerator})::numeric / nullif(({denominator})::numeric, 0))"
        if float(ratio_divisor) != 1.0:
            expr = f"(({expr}) / {float(ratio_divisor)!r})"
    elif measure_column:
        expr = _agg_expr(aggregation, measure_column, source_filter)
    else:
        expr = "count(t0.*)"
    selects.append(f"{expr} as {_ident('value')}")

    join_sql = ""
    for join in joins or []:
        alias = join["alias"]
        if alias == "t0":
            continue
        join_type = "left" if join.get("join_type", "LEFT").upper() == "LEFT" else "inner"
        join_sql += (
            f" {join_type} join {_ident(join['schema'])}.{_ident(join['table'])} {alias}"
            f" on t0.{_ident(join['left_column'])} = {alias}.{_ident(join['right_column'])}"
        )

    group_sql = f" group by {', '.join(group_by)}" if group_by else ""
    order_sql = f" order by {', '.join(group_by)}" if group_by else " order by 1"
    sql = (
        f"select {', '.join(selects)} from {_ident(main_schema)}.{_ident(main_table)} t0"
        f"{join_sql}{group_sql}{order_sql} limit :lim"
    )
    url = build_url(
        datasource.host, datasource.port, datasource.database_name,
        datasource.username, decrypt_text(datasource.password_cipher),
    )
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("set statement_timeout = '10000'"))
            result = conn.execute(text(sql), {"lim": max(1, min(int(limit), 100))})
            columns = list(result.keys())
            rows = [[_json(v) for v in row] for row in result.fetchall()]
        return columns, rows
    finally:
        engine.dispose()


def _json(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    return value
