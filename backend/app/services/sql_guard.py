"""Conservative PostgreSQL SELECT policy; database grants remain a second boundary."""
from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError
from sqlglot.optimizer.scope import traverse_scope

ALLOWED_VIEWS = frozenset({
    "v_observations",
    "v_latest_observations",
    "v_alerts",
    "v_forecasts",
    "v_area_daily",
    "v_forecast_grid_summary",
    "v_mhw_events",
})
ALLOWED_FUNCTIONS = frozenset({
    "ABS", "AVG", "SUM", "COUNT", "MIN", "MAX", "ROUND", "COALESCE", "NULLIF",
    "GREATEST", "LEAST", "CEIL", "FLOOR", "STDDEV", "STDDEV_POP", "STDDEV_SAMP",
    "VARIANCE", "VAR_POP", "VAR_SAMP", "LAG", "LEAD", "ROW_NUMBER", "RANK", "DENSE_RANK",
    "FIRST_VALUE", "LAST_VALUE", "NTH_VALUE", "CAST", "TRY_CAST", "EXTRACT",
    "DATE_TRUNC", "TIMESTAMP_TRUNC", "DATE_PART", "CURRENT_DATE", "CURRENT_TIMESTAMP",
    "LOWER", "UPPER", "LENGTH", "TRIM", "SUBSTRING", "CONCAT", "CONCAT_WS", "TO_CHAR",
    "DATE", "TS_OR_DS_TO_DATE", "TIME_TO_STR", "STR_TO_TIME", "IF", "CASE",
    "DATE_ADD", "DATE_SUB", "DATE_DIFF", "TIMESTAMP_ADD", "TIMESTAMP_SUB", "TIMESTAMP_DIFF", "EXISTS",
    "AND", "OR", "NOT", "OCEAN_HAVERSINE_KM",
})
ALLOWED_CASTS = frozenset({
    "INT", "BIGINT", "SMALLINT", "TINYINT", "FLOAT", "DOUBLE", "DECIMAL", "NUMERIC",
    "BOOLEAN", "TEXT", "VARCHAR", "CHAR", "DATE", "TIMESTAMP", "TIMESTAMPTZ", "INTERVAL",
})
FORBIDDEN_NODES = frozenset({
    "insert", "update", "delete", "merge", "create", "drop", "alter", "command", "copy",
    "transaction", "commit", "rollback", "grant", "revoke", "into", "lock", "set",
    "use", "execute", "call", "pragma", "attach", "detach", "loaddata", "lateral",
    "tablesample", "parameter", "placeholder", "sessionparameter", "dot", "pivot", "operator",
})


class UnsafeSQL(ValueError):
    """A query violates the public science-query policy."""


def validate_sql(sql: str, max_rows: int = 500) -> str:
    """Return normalized SELECT SQL with a hard outer result limit.

    No raw SQL is executed. Unknown functions, schemas and write nodes fail closed.
    CTEs and window aggregates are supported, including UNION queries.
    """
    if not sql.strip() or len(sql) > 16000:
        raise UnsafeSQL("SQL 不能为空且不得超过 16000 个字符")
    try:
        statements = [query for query in sqlglot.parse(sql, read="postgres") if query is not None]
    except (ParseError, RecursionError) as exc:
        raise UnsafeSQL("SQL 语法无法通过 PostgreSQL 解析") from exc
    if len(statements) != 1:
        raise UnsafeSQL("每次只能执行一条只读查询")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise UnsafeSQL("仅允许 SELECT 或只读集合查询")
    nodes = list(tree.walk())
    if len(nodes) > 1200:
        raise UnsafeSQL("查询过于复杂，请减少嵌套与表达式")
    physical_views = set()
    # Resolve actual relations within each lexical scope. A global CTE-name set
    # permits a nested CTE alias to hide an outer physical system table.
    try:
        for scope in traverse_scope(tree):
            for _, source in scope.selected_sources.values():
                if isinstance(source, exp.Table):
                    name = source.name.lower()
                    if name not in ALLOWED_VIEWS or source.catalog or (source.db and source.db.lower() != "public"):
                        raise UnsafeSQL(f"数据源不在允许列表中：{name}")
                    physical_views.add(name)
    except UnsafeSQL:
        raise
    except Exception as exc:
        raise UnsafeSQL("无法可靠解析查询作用域") from exc
    for node in nodes:
        node.comments = None
        if node.key.lower() in FORBIDDEN_NODES:
            raise UnsafeSQL(f"不允许的 SQL 结构：{node.key}")
        if isinstance(node, exp.With) and node.args.get("recursive"):
            raise UnsafeSQL("不允许递归 CTE")
        if isinstance(node, exp.Table):
            name = node.name.lower()
            if not isinstance(node.this, exp.Identifier) or node.catalog or (node.db and node.db.lower() != "public"):
                raise UnsafeSQL("只允许访问 public 中的海洋分析视图")
        if isinstance(node, exp.Func):
            function_name = node.name.upper() if isinstance(node, exp.Anonymous) else node.sql_name().upper()
            if function_name not in ALLOWED_FUNCTIONS:
                raise UnsafeSQL(f"函数未获授权：{function_name}")
        if isinstance(node, exp.DataType):
            type_name = node.this.value if hasattr(node.this, "value") else str(node.this)
            if type_name.upper() not in ALLOWED_CASTS:
                raise UnsafeSQL("仅允许基础数值、文本和日期类型转换")
    if not physical_views:
        raise UnsafeSQL("查询必须使用至少一个授权海洋数据视图")
    if len(list(tree.find_all(exp.Join))) > 6:
        raise UnsafeSQL("单次查询最多允许六次关联")
    if max_rows < 1 or max_rows > 5000:
        raise UnsafeSQL("结果上限配置无效")
    normalized = tree.sql(dialect="postgres")
    # Wrapping rather than replacing LIMIT also preserves a user's smaller LIMIT.
    return f"SELECT * FROM ({normalized}) AS ocean_query LIMIT {max_rows + 1}"
