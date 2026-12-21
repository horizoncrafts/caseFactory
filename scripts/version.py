"""Compute or write a directory's content hash in VERSION."""

import argparse
import hashlib
from pathlib import Path

CACHES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", ".dlt"}


def content_hash(directory: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*"), key=Path.as_posix):
        relative = path.relative_to(directory)
        if not path.is_file() or CACHES.intersection(relative.parts[:-1]):
            continue
        if relative.as_posix() in {"VERSION", "CHANGELOG.md"} or path.name == ".DS_Store":
            continue
        if path.suffix in {".pyc", ".pyo", ".duckdb", ".wal"}:
            continue
        data = path.read_bytes()
        digest.update(f"{relative.as_posix()}\0{len(data)}\0".encode())
        digest.update(data)
    return digest.hexdigest()[:12]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    try:
        directory = args.directory.resolve(strict=True)
        digest = content_hash(directory)
        if args.write:
            (directory / "VERSION").write_text(f"{digest}\n")
        print(digest)
    except OSError as exc:
        raise SystemExit(str(exc))
