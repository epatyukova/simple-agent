from __future__ import annotations

from typing import Any, NoReturn

import psycopg
from pglast import ast, enums, parse_sql
from pglast.parser import ParseError

from .contracts import QueryError, QueryResult
from .schema import FUNCTIONS, TABLES

DISPLAY_ROWS = 100
STATEMENT_TIMEOUT_MS = 3000
MAX_SQL_CHARS = 6000

# Fail closed on new AST node types. Names, calls, operators, and nested SELECTs
# receive additional checks below, including inside grouping and window clauses.
ALLOWED_NODES = frozenset(
    """
    A_Const A_Expr A_Star Alias BoolExpr Boolean BooleanTest CaseExpr CaseWhen
    CoalesceExpr ColumnRef Float FuncCall GroupingSet Integer JoinExpr MinMaxExpr
    NullTest RangeSubselect RangeVar ResTarget SelectStmt SortBy SQLValueFunction
    String SubLink TypeCast TypeName WindowDef
    """.split()
)
OPERATORS = frozenset("+ - * / % ^ = <> != < <= > >= || ~~ !~~ ~~* !~~*".split())
BETWEEN_KINDS = frozenset(
    {
        enums.A_Expr_Kind.AEXPR_BETWEEN,
        enums.A_Expr_Kind.AEXPR_NOT_BETWEEN,
        enums.A_Expr_Kind.AEXPR_BETWEEN_SYM,
        enums.A_Expr_Kind.AEXPR_NOT_BETWEEN_SYM,
    }
)
CASTS = frozenset(
    """
    bool bpchar date float4 float8 int2 int4 int8 interval numeric text time timestamp
    timestamptz timetz varchar
    """.split()
)
TIME_VALUES = frozenset(
    {
        enums.SQLValueFunctionOp.SVFOP_CURRENT_DATE,
        enums.SQLValueFunctionOp.SVFOP_CURRENT_TIMESTAMP,
        enums.SQLValueFunctionOp.SVFOP_CURRENT_TIMESTAMP_N,
        enums.SQLValueFunctionOp.SVFOP_LOCALTIMESTAMP,
        enums.SQLValueFunctionOp.SVFOP_LOCALTIMESTAMP_N,
    }
)


def _reject(reason: str) -> NoReturn:
    raise QueryError("rejected", f"Query rejected: {reason}")


def _check_name(parts: tuple[Any, ...], allowed: frozenset[str], reason: str) -> None:
    name = tuple(part.sval for part in parts)
    if not name or name[:-1] not in {(), ("pg_catalog",)} or name[-1] not in allowed:
        _reject(reason)


def _check(node: Any, visible_ctes: frozenset[str]) -> None:
    if isinstance(node, tuple):
        for item in node:
            _check(item, visible_ctes)
        return
    if not isinstance(node, ast.Node):
        return
    if type(node).__name__ not in ALLOWED_NODES:
        _reject("this SQL construct is outside the supported SELECT subset.")

    if isinstance(node, ast.SelectStmt):
        if node.intoClause or node.lockingClause or node.valuesLists:
            _reject("SELECT INTO, row locks, and VALUES are not supported.")
        if not node.targetList and not (node.larg and node.rarg):
            _reject("SELECT must specify at least one result column.")
        if node.withClause:
            if node.withClause.recursive:
                _reject("recursive CTEs are not supported.")
            local_ctes: set[str] = set()
            for cte in node.withClause.ctes:
                if not isinstance(cte.ctequery, ast.SelectStmt) or cte.ctename in local_ctes:
                    _reject("CTEs must have distinct names and contain only SELECT queries.")
                _check(cte.ctequery, visible_ctes)
                local_ctes.add(cte.ctename)
                visible_ctes |= {cte.ctename}
    elif isinstance(node, ast.RangeVar):
        from_cte = node.schemaname is None and node.relname in visible_ctes
        from_dataset = node.schemaname in {None, "public"} and node.relname in TABLES
        if node.catalogname is not None or not (from_cte or from_dataset):
            _reject("use only approved Pagila tables and CTEs visible in this query.")
    elif isinstance(node, ast.FuncCall):
        _check_name(node.funcname, FUNCTIONS, "this function is not allowed.")
    elif isinstance(node, ast.A_Expr) and node.kind not in BETWEEN_KINDS:
        _check_name(node.name, OPERATORS, "this operator is not allowed.")
    elif isinstance(node, ast.SortBy) and node.useOp:
        _check_name(node.useOp, OPERATORS, "this sort operator is not allowed.")
    elif isinstance(node, ast.TypeName):
        _check_name(node.names, CASTS, "this cast type is not allowed.")
        if node.setof or node.pct_type or node.arrayBounds:
            _reject("only scalar built-in casts are supported.")
    elif isinstance(node, ast.SQLValueFunction) and node.op not in TIME_VALUES:
        _reject("this SQL value is not allowed.")

    for field in node:
        if field != "withClause":
            _check(getattr(node, field), visible_ctes)


def validate_sql(sql: str) -> None:
    if not 0 < len(sql) <= MAX_SQL_CHARS or "\0" in sql:
        _reject("expected a single SELECT of at most 6000 characters.")
    try:
        statements = parse_sql(sql)
        if len(statements) != 1 or not isinstance(statements[0].stmt, ast.SelectStmt):
            _reject("expected exactly one SELECT statement.")
        _check(statements[0].stmt, frozenset())
    except (ParseError, UnicodeError, RecursionError):
        raise QueryError(
            "rejected", "Query rejected: expected valid PostgreSQL SELECT syntax."
        ) from None


REPAIRABLE = {
    "42601": "PostgreSQL reported a syntax error.",
    "42P01": "PostgreSQL could not resolve a table or alias.",
    "42703": "PostgreSQL could not resolve a column.",
    "42702": "PostgreSQL reported an ambiguous column.",
    "42725": "PostgreSQL reported an ambiguous function.",
    "42883": "PostgreSQL could not resolve a function or operator for the given types.",
}


def _execution_error(error: psycopg.Error, executed: bool) -> QueryError:
    state = error.sqlstate
    if state == "57014":
        return QueryError(
            "timeout", "The query timed out. Try a narrower filter.", executed=executed
        )
    if state in REPAIRABLE:
        return QueryError("repairable", REPAIRABLE[state], executed=executed)
    if isinstance(error, psycopg.OperationalError):
        return QueryError("unavailable", "PostgreSQL is unavailable. Check the local database.")
    return QueryError(
        "execution", "PostgreSQL could not run the query. Try rephrasing.", executed=executed
    )


class Pagila:
    def __init__(
        self, password: str | None, port: int = 5433, *, timeout_ms: int = STATEMENT_TIMEOUT_MS
    ) -> None:
        self.password = password
        self.port = port
        self.timeout_ms = timeout_ms

    def execute(self, sql: str) -> QueryResult:
        validate_sql(sql)
        if not self.password:
            raise QueryError("unavailable", "Set PAGILA_READER_PASSWORD before querying Pagila.")
        try:
            connection = psycopg.connect(
                host="127.0.0.1",
                port=self.port,
                dbname="pagila",
                user="pagila_reader",
                password=self.password,
                connect_timeout=3,
            )
        except psycopg.Error:
            raise QueryError(
                "unavailable", "Cannot connect to Pagila. Check Compose and the reader settings."
            ) from None

        executed = False
        try:
            with connection, connection.transaction():
                connection.execute("SET TRANSACTION READ ONLY")
                connection.execute("SET LOCAL search_path TO pg_catalog, public, pg_temp")
                connection.execute("SET LOCAL TIME ZONE 'UTC'")
                connection.execute(
                    "SELECT set_config('statement_timeout', %s, true)", (f"{self.timeout_ms}ms",)
                )
                with connection.cursor(name="pagila_result") as cursor:
                    executed = True
                    cursor.execute(sql)
                    rows = cursor.fetchmany(DISPLAY_ROWS + 1)
                    columns = tuple(column.name for column in (cursor.description or ()))
                    return QueryResult(
                        columns, tuple(rows[:DISPLAY_ROWS]), len(rows) > DISPLAY_ROWS
                    )
        except psycopg.Error as error:
            raise _execution_error(error, executed) from None
