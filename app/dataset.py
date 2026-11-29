"""Liest die LeTTo-Datensatzvariablen (VarHashDto) als einfache Name -> {value, unit} Zuordnung."""

import json
import re
from typing import Any, Optional

_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"


def _read(value: Any, name: str) -> Any:
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def _json_object(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _number(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return value
    return value


def _clean_unit(unit: Any) -> str:
    text = str(unit or "").strip()
    text = text.split(",", 1)[0].strip().strip("'\"")
    return "" if re.fullmatch(_NUMBER, text) else text


def extract_variables(var_hash: Any) -> dict[str, dict[str, Any]]:
    """Gibt {name: {"value": ..., "unit": ...}} zurück."""
    mapping = _read(var_hash, "vars")
    if not isinstance(mapping, dict):
        mapping = var_hash if isinstance(var_hash, dict) else {}
    result: dict[str, dict[str, Any]] = {}
    for name, dto in mapping.items():
        calc = _read(dto, "calcErgebnisDto")
        parsed = _json_object(_read(calc, "json_value") or _read(calc, "json"))
        text: Optional[str] = _read(calc, "string")
        if "d" in parsed:
            value = _number(parsed["d"])
        elif isinstance(text, str):
            match = re.match(rf"^\s*({_NUMBER})", text)
            value = _number(match.group(1)) if match else text
        else:
            value = text
        unit = parsed.get("originalEinheitString") or parsed.get("grundEinheitString")
        if not unit and isinstance(text, str):
            quoted = re.search(r"'([^']+)'", text)
            unit = quoted.group(1) if quoted else _read(dto, "ze")
        result[str(name)] = {"value": value, "unit": _clean_unit(unit)}
    return result


def plain_values(variables: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {name: entry["value"] for name, entry in variables.items()}
