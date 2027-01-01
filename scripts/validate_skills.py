"""Validate this repository's portable skill bundle (requires the existing dev extra)."""

from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = (
    "schema-test-data",
    "query-test-data",
    "relational-test-fixtures",
    "data-pipeline-test-pack",
    "schema-change-regression",
    "databricks-test-data",
    "agent-test-environment",
    "multimodel-consistency-tests",
    "ontology-shacl-test-data",
    "synthetic-metadata-catalog",
    "metadata-agent-evaluation",
)

_FRONTMATTER = {"name", "description", "license", "compatibility", "metadata"}
_CREDENTIAL_LITERAL = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,})\b"
)
_PRODUCTION_URI = re.compile(r"^(?:s3a?|abfss?|gs|dbfs):/?/?.*\b(?:prod|production)\b", re.I)


def validate(root=ROOT):
    errors = []
    found = {p.parent.name for p in (root / "skills").glob("*/SKILL.md")}
    if found != set(SKILLS):
        errors.append(f"Expected {len(SKILLS)} workflow skills; found {sorted(found)}")
    for name in SKILLS:
        directory = root / "skills" / name
        path = directory / "SKILL.md"
        if not path.exists():
            errors.append(f"Missing {path}")
            continue
        text = path.read_text(encoding="utf-8")
        parts = text.splitlines()
        try:
            separator = parts.index("---", 1) if parts and parts[0] == "---" else 0
        except ValueError:
            separator = 0
        if not separator:
            errors.append(f"{path}: YAML frontmatter required")
            continue
        try:
            metadata = yaml.safe_load("\n".join(parts[1:separator]))
        except yaml.YAMLError as exc:
            errors.append(f"{path}: {exc}")
            continue
        if not isinstance(metadata, dict):
            errors.append(f"{path}: frontmatter must be a mapping")
            continue
        if (
            metadata.get("name") != name
            or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)
            or len(name) > 64
        ):
            errors.append(f"{path}: invalid/mismatched name")
        for field, maximum in (("description", 1024), ("compatibility", 500)):
            value = metadata.get(field, "")
            if not isinstance(value, str) or not 0 < len(value) <= maximum:
                errors.append(f"{path}: {field} must contain 1..{maximum} characters")
        if "allowed-tools" in metadata:
            errors.append(f"{path}: this bundle must not pre-approve tools")
        if set(metadata) - _FRONTMATTER - {"allowed-tools"}:
            errors.append(f"{path}: unsupported frontmatter fields")
        if "license" in metadata and (
            not isinstance(metadata["license"], str) or not metadata["license"].strip()
        ):
            errors.append(f"{path}: license must be non-empty text")
        extra = metadata.get("metadata", {})
        if not isinstance(extra, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in extra.items()
        ):
            errors.append(f"{path}: metadata must map strings to strings")
        if len(parts) - separator - 1 > 200:
            errors.append(f"{path}: move lengthy detail to references")
        if not list((directory / "references").glob("*.md")) or not list(
            (directory / "examples").glob("*.py")
        ):
            errors.append(f"{path}: references and executable examples are required")
        for document in directory.rglob("*.md"):
            if not document.resolve().is_relative_to(directory.resolve()):
                errors.append(f"{document}: resource escapes skill directory")
                continue
            for target in re.findall(
                r"\[[^\]]*\]\(([^)]+)\)", document.read_text(encoding="utf-8")
            ):
                if target.startswith(("https://", "http://", "#")):
                    continue
                destination = (document.parent / target.split("#", 1)[0]).resolve()
                if not destination.is_relative_to(directory.resolve()) or not destination.is_file():
                    errors.append(f"{document}: missing/non-portable resource link {target}")
        for script in directory.rglob("*.py"):
            if not script.resolve().is_relative_to(directory.resolve()):
                errors.append(f"{script}: resource escapes skill directory")
                continue
            try:
                tree = ast.parse(
                    script.read_text(encoding="utf-8"), filename=str(script), feature_version=(3, 9)
                )
                compile(tree, str(script), "exec")
            except SyntaxError as exc:
                errors.append(f"{script}: {exc}")
                continue
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Constant)
                    and isinstance(node.value, str)
                    and (
                        _CREDENTIAL_LITERAL.search(node.value) or _PRODUCTION_URI.search(node.value)
                    )
                ):
                    errors.append(
                        f"{script}:{node.lineno}: unsafe credential or destination literal"
                    )
                if (
                    isinstance(node, ast.ImportFrom)
                    and node.module
                    and node.module.startswith("great_generator")
                ):
                    try:
                        module = importlib.import_module(node.module)
                    except ImportError:
                        errors.append(f"{script}: unable to import {node.module}")
                        continue
                    for alias in node.names:
                        if alias.name.startswith("_") and not alias.name.startswith("__"):
                            errors.append(f"{script}: non-public API {node.module}.{alias.name}")
                        elif not hasattr(module, alias.name):
                            errors.append(f"{script}: nonexistent API {node.module}.{alias.name}")
    return errors


if __name__ == "__main__":
    problems = validate()
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"{len(SKILLS)} skills validated: metadata, links, syntax and imported package APIs.")
