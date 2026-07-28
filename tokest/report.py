"""Per-file token estimates plus an optional sqlite result cache."""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

from . import heuristics

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "dist", "build"}
TEXT_SUFFIXES = {
    ".py", ".md", ".txt", ".json", ".csv", ".toml", ".cfg", ".ini", ".sh", ".yml", ".yaml",
}


@dataclass(frozen=True)
class FileEstimate:
    """One report row: a file and its measured sizes."""

    path: str
    characters: int
    lines: int
    tokens: int

    def as_row(self) -> tuple:
        return (self.path, self.characters, self.lines, self.tokens)


@dataclass(frozen=True)
class Report:
    """Aggregated estimates for a single run."""

    model: str
    files: Sequence[FileEstimate]

    @property
    def total_tokens(self) -> int:
        return sum(item.tokens for item in self.files)

    @property
    def total_characters(self) -> int:
        return sum(item.characters for item in self.files)

    def ranked(self, limit: int = 10) -> List[FileEstimate]:
        """Return the heaviest files first, breaking ties by path."""
        ordered = sorted(self.files, key=lambda item: (-item.tokens, item.path))
        return ordered[:limit]

    def to_dict(self) -> dict:
        return {
            "model": self.model,
            "files": [item.as_row() for item in self.files],
            "total_tokens": self.total_tokens,
            "total_characters": self.total_characters,
        }


def is_candidate(path: Path) -> bool:
    """Decide whether ``path`` looks like a text file worth scanning."""
    if path.suffix.lower() not in TEXT_SUFFIXES:
        return False
    return not any(part in SKIP_DIRS for part in path.parts)


def iter_text_files(root: Path, excludes: Sequence[str] = ()) -> Iterable[Path]:
    """Yield candidate files under ``root`` in sorted order."""
    for candidate in sorted(root.rglob("*")):
        if not candidate.is_file() or not is_candidate(candidate):
            continue
        rel = candidate.relative_to(root).as_posix()
        if any(pattern and pattern in rel for pattern in excludes):
            continue
        yield candidate


def read_text(path: Path) -> Optional[str]:
    """Return decoded text, or ``None`` when the file is not readable UTF-8."""
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return None


def digest(text: str, model: str) -> str:
    """Build a cache key from the heuristic name and the file contents."""
    payload = f"{model}\0{text}".encode("utf-8", errors="replace")
    return hashlib.sha256(payload).hexdigest()


class Cache:
    """Tiny sqlite cache keyed by heuristic name and content digest."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS estimates ("
            " key TEXT PRIMARY KEY,"
            " model TEXT NOT NULL,"
            " tokens INTEGER NOT NULL"
            ")"
        )
        self._conn.commit()

    def get(self, key: str) -> Optional[int]:
        row = self._conn.execute(
            "SELECT tokens FROM estimates WHERE key = ?", (key,)
        ).fetchone()
        return int(row[0]) if row else None

    def put(self, key: str, model: str, tokens: int) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO estimates (key, model, tokens) VALUES (?, ?, ?)",
            (key, model, tokens),
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()


def estimate_file(
    path: Path, root: Path, heuristic, cache: Optional[Cache] = None
) -> Optional[FileEstimate]:
    """Estimate a single file, consulting ``cache`` when provided."""
    text = read_text(path)
    if text is None:
        return None
    key = digest(text, heuristic.name)
    tokens = cache.get(key) if cache else None
    if tokens is None:
        tokens = heuristic.count(text)
        if cache:
            cache.put(key, heuristic.name, tokens)
    rel = path.relative_to(root).as_posix()
    return FileEstimate(rel, len(text), len(text.splitlines()), tokens)


def build_report(
    root: Path,
    model: str,
    excludes: Sequence[str] = (),
    cache_path: Optional[Path] = None,
) -> Report:
    """Scan ``root`` and return a report for ``model``."""
    heuristic = heuristics.get(model)
    cache = Cache(cache_path) if cache_path else None
    try:
        rows = []
        for path in iter_text_files(root, excludes):
            item = estimate_file(path, root, heuristic, cache)
            if item is not None:
                rows.append(item)
        return Report(model=model, files=tuple(rows))
    finally:
        if cache:
            cache.close()
