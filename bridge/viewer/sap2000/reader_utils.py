"""Lectura de tablas de SAP2000 (DatabaseTables), recortada de reader_utils.py del puente.

Solo quedan las funciones que usa el exportador; el resto (filtros, grupos, patrones «para mostrar») se retiró
porque no se ejecuta aquí y arrastraba imports a módulos que este repositorio no incluye.
"""

from __future__ import annotations

import ast
from typing import Any


def _names(result: Any) -> list[str]:
    if isinstance(result, (list, tuple)):
        if len(result) >= 2 and isinstance(result[0], int):
            parsed = _names(result[1])
            if parsed:
                return parsed
        if result and all(isinstance(item, str) for item in result):
            return [str(item) for item in result]
        for item in result:
            if isinstance(item, (list, tuple)) and all(isinstance(x, str) for x in item):
                return [str(x) for x in item]
            if isinstance(item, str):
                parsed = _parse_names_literal(item)
                if parsed:
                    return parsed
        for item in reversed(result):
            if isinstance(item, (list, tuple)):
                return [str(x) for x in item]
            if isinstance(item, str):
                parsed = _parse_names_literal(item)
                if parsed:
                    return parsed
                return [item]
        return []
    if isinstance(result, str):
        parsed = _parse_names_literal(result)
        if parsed:
            return parsed
        if _looks_like_count_or_return_code(result):
            return []
        return [result]
    return []


def _parse_names_literal(value: str) -> list[str]:
    text = str(value or "").strip()
    if not (text.startswith("(") or text.startswith("[")) or "'" not in text:
        return []
    try:
        parsed = ast.literal_eval(text)
    except Exception:
        return []
    if isinstance(parsed, (list, tuple)) and all(isinstance(item, str) for item in parsed):
        return [str(item) for item in parsed]
    return []


def _looks_like_count_or_return_code(value: str) -> bool:
    text = str(value or "").strip()
    return text.isdigit() or (text.startswith("-") and text[1:].isdigit())


def _available_database_tables(db: Any) -> list[str]:
    for call in (
        lambda: db.GetAvailableTables(),
        lambda: db.GetAvailableTables(0, [], [], []),
        lambda: db.GetAllTables(),
    ):
        try:
            names = _names(call())
            if names:
                return names
        except Exception:
            continue
    return []


def _get_database_table_for_display(db: Any, key: str) -> tuple[list[str], list[list[Any]]] | None:
    attempts = [
        lambda: db.GetTableForDisplayArray(key, "", "ALL"),
        lambda: db.GetTableForDisplayArray(key, [], "ALL", 0, [], 0, []),
        lambda: db.GetTableForDisplayArray(key, [], "", 0, [], 0, []),
        lambda: db.GetTableForDisplayArray(key, "", "", 0, [], 0, []),
    ]
    last: Any = None
    for call in attempts:
        try:
            result = call()
        except Exception as exc:
            last = exc
            continue
        parsed = _parse_database_table_result(result)
        if parsed is not None:
            return parsed
        last = result
    if isinstance(last, Exception):
        raise last
    return None


def _parse_database_table_result(result: Any) -> tuple[list[str], list[list[Any]]] | None:
    if not isinstance(result, (tuple, list)):
        return None
    values = list(result)
    arrays = [list(item) for item in values if isinstance(item, (list, tuple))]
    if len(arrays) < 2:
        return None

    name_array = _pick_field_names_array(arrays)
    if name_array is None:
        return None
    columns = [str(item) for item in name_array]

    flat_data = _pick_flat_table_data(arrays, len(columns), exclude=name_array)
    if not flat_data:
        return columns, []

    rows = []
    width = len(columns)
    for index in range(0, len(flat_data), width):
        chunk = flat_data[index : index + width]
        if len(chunk) == width:
            rows.append(chunk)
    return columns, rows


def _pick_field_names_array(arrays: list[list[Any]]) -> list[Any] | None:
    """Returns the actual array object (not a copy) chosen as the column-name
    echo, so callers can exclude it by identity when picking the flat data
    array — needed because for a 1-row table both arrays have equal length
    and can't be told apart by length alone (see _pick_flat_table_data).

    The data array is flat (rows x columns) and also all strings, so it can
    contain words such as "Frame" and must never win on content: the column
    names are the shortest all-string array (the first one when tied, as the
    API returns the field names before the data)."""
    candidates = [array for array in arrays if array and all(isinstance(item, str) for item in array)]
    if not candidates:
        return None
    return min(candidates, key=len)


def _pick_flat_table_data(arrays: list[list[Any]], width: int, exclude: list[Any] | None = None) -> list[Any]:
    # len(array) >= width (not strict >) so a genuine 1-row table (data array
    # the same length as the column-name array) isn't discarded — `exclude`
    # (the actual column-name array, by identity) is what tells the two
    # apart in that case, not length.
    candidates = [
        array
        for array in arrays
        if array is not exclude and len(array) >= width and len(array) % width == 0
    ]
    if not candidates:
        return []
    return max(candidates, key=len)
