"""Azure SQL / SQL Server pieces the models and queries need: the native VECTOR type, "JSON array
contains any of these values" and NULLS LAST ordering (which T-SQL has no syntax for)."""

import json
from collections.abc import Iterable, Sequence

from sqlalchemy import ColumnElement, Float, UnicodeText, case, cast, exists, func, literal, literal_column, select, type_coerce
from sqlalchemy.types import NVARCHAR, UserDefinedType


class Vector(UserDefinedType):
    """VECTOR(n) column (float32). Sent to the server as a JSON array string and CAST to VECTOR; read back
    as NVARCHAR(MAX) JSON, so it works with any ODBC driver version. Python side: list[float]."""

    cache_ok = True

    def __init__(self, dim: int) -> None:
        self.dim = dim

    def get_col_spec(self, **kw) -> str:
        return f"VECTOR({self.dim})"

    def bind_processor(self, dialect):
        def process(value):
            return None if value is None else json.dumps([float(x) for x in value])
        return process

    def result_processor(self, dialect, coltype):
        def process(value):
            return json.loads(value) if isinstance(value, str) else value
        return process

    def bind_expression(self, bindvalue):
        # pyodbc sends a long unicode parameter over the wire as ntext, and VECTOR's explicit-conversion
        # rules exclude that deprecated LOB type; cast through NVARCHAR(MAX) first (ntext -> nvarchar(max)
        # -> vector are both allowed) rather than straight to VECTOR.
        return cast(cast(bindvalue, NVARCHAR(None)), self)

    def column_expression(self, col):
        return type_coerce(cast(col, UnicodeText), self)

    class comparator_factory(UserDefinedType.Comparator):
        def cosine_distance(self, other) -> ColumnElement[float]:
            """0 = same direction, 2 = opposite (like pgvector's <=>): similarity = 1 - distance."""
            other = literal(other, type_=self.type) if isinstance(other, (list, tuple)) else other
            return func.VECTOR_DISTANCE(literal_column("'cosine'"), self.expr, other, type_=Float)


def json_has_any(column, values: Iterable[str]) -> ColumnElement[bool]:
    """The JSON array in `column` contains at least one of `values` (Postgres: jsonb ?| array)."""
    items = func.openjson(column).table_valued("value")
    return exists(select(literal_column("1")).select_from(items).where(items.c.value.in_(list(values))))


def nulls_last(column, *, desc: bool = False) -> Sequence[ColumnElement]:
    """ORDER BY terms putting NULLs last (SQL Server sorts NULL lowest: first ascending, last descending)."""
    if desc:
        return [column.desc()]
    return [case((column.is_(None), literal_column("1")), else_=literal_column("0")), column.asc()]
