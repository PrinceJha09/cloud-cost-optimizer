"""Reading and writing the project's text and JSON files (always UTF-8)."""

import json
from pathlib import Path
from typing import Any

from .errors import OptimizerError


def write_text(path: Path, text: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        raise OptimizerError(f"Could not write {path}: {error}") from error


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise OptimizerError(f"Could not read {path}: {error}") from error


def write_json(path: Path, data: Any) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_json(path: Path) -> Any:
    try:
        return json.loads(read_text(path))
    except json.JSONDecodeError as error:
        raise OptimizerError(f"{path.name} is not valid JSON: {error}") from error
