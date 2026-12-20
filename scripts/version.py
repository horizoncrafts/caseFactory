"""Check a directory's content hash against VERSION. Only library directories can be stamped."""

import argparse
import hashlib
from pathlib import Path

LIBRARY = Path(__file__).resolve().parents[1] / "library"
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


def check_version(directory: Path, *, write: bool = False) -> str:
    directory = directory.resolve(strict=True)
    target = directory / "VERSION"
    in_library = directory == LIBRARY / "_template" or directory.parent in {
        LIBRARY / "mockups", LIBRARY / "runtime"
    }
    if write and (not in_library or target.is_symlink()):
        raise ValueError(f"{directory}: only library directories can be versioned")

    if not write and not target.is_file():
        raise ValueError(f"missing {target}")
    text = target.read_text() if target.exists() else ""
    current, _, notes = text.partition("\n")
    if not in_library and notes.strip():
        raise ValueError(f"{target}: review local edits before replacement:\n{notes.strip()}")
    actual = content_hash(directory)
    if write:
        target.write_text(f"{actual}\n{notes}")
    elif current.strip() != actual:
        raise ValueError(f"{target}: expected {current or 'a hash'}, found {actual} on disk")
    return actual


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    try:
        print(check_version(args.directory, write=args.write))
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
