"""Small, local JSON artifacts shared by offline AI testing helpers."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

MAX_CONTRACT_BYTES = 128 * 1024
MAX_ARTIFACT_BYTES = 8 * 1024 * 1024


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON member: {key!r}.")
        result[key] = value
    return result


def _invalid_constant(value: str) -> Any:
    raise ValueError(f"{value} is not a JSON number.")


def parse_json(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)


def json_text(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False)


def fingerprint(value: Any) -> str:
    return hashlib.sha256(json_text(value).encode("utf-8")).hexdigest()


def read_contract(source: Any) -> Any:
    """Read a bounded local JSON file or take a detached copy of JSON data."""
    try:
        if isinstance(source, (str, Path)):
            if "://" in str(source):
                raise ValueError("Pass a local JSON path, not a URL.")
            with Path(source).open("rb") as stream:
                value = stream.read(MAX_CONTRACT_BYTES + 1)
        else:
            value = json_text(dict(source) if isinstance(source, Mapping) else source).encode(
                "utf-8"
            )
        if len(value) > MAX_CONTRACT_BYTES:
            raise ValueError("Contracts are limited to 128 KiB.")
        return parse_json(value.decode("utf-8"))
    except (TypeError, RecursionError, UnicodeError) as error:
        raise ValueError("Expected a bounded JSON-compatible contract.") from error


def write_artifacts(
    destination: str | Path, entries: Mapping[str, str], *, overwrite: bool
) -> dict[str, Path]:
    """Write only the fixed internal filenames supplied by the caller."""
    if "://" in str(destination):
        raise ValueError("Artifact output must be a local directory.")
    root = Path(destination)
    if sum(len(body.encode("utf-8")) for body in entries.values()) > MAX_ARTIFACT_BYTES * 2:
        raise ValueError("Artifact bundle exceeds the local export budget.")
    paths = {name: root / name for name in entries}
    for path in paths.values():
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Artifact output is not a regular file: {path.name}.")
        if path.exists() and not overwrite:
            raise FileExistsError(path)
    root.mkdir(parents=True, exist_ok=True)
    for name, path in paths.items():
        with path.open("w" if overwrite else "x", encoding="utf-8", newline="\n") as file:
            file.write(entries[name])
    return paths


def jsonl(rows: Iterable[Any]) -> str:
    return "".join(json_text(row) + "\n" for row in rows)


def bounded_count(value: int, label: str, maximum: int, *, minimum: int = 1) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be an integer from {minimum} to {maximum}.")
    return value
