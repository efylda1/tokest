"""Pluggable token-count heuristics for decoded text.

Heuristics are cheap approximations. They let a repository compare relative
file sizes without pulling a tokenizer into a standard-library-only project.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List

_WORD_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)


@dataclass(frozen=True)
class Heuristic:
    """A named mapping from decoded text to an estimated token count."""

    name: str
    description: str
    func: Callable[[str], int]

    def count(self, text: str) -> int:
        """Return a non-negative estimate for ``text``."""
        value = int(self.func(text))
        return value if value > 0 else 0


def char_ratio(text: str, ratio: float = 4.0) -> int:
    """Estimate one token per ``ratio`` characters, rounding up."""
    if not text:
        return 0
    return math.ceil(len(text) / ratio)


def word_piece(text: str) -> int:
    """Estimate by splitting on words and punctuation, adding a margin."""
    pieces = _WORD_RE.findall(text)
    if not pieces:
        return 0
    return len(pieces) + len(pieces) // 6


def byte_bucket(text: str) -> int:
    """Estimate from UTF-8 byte length using four-byte buckets."""
    raw = text.encode("utf-8", errors="replace")
    return math.ceil(len(raw) / 4)


def line_aware(text: str) -> int:
    """Blend the character ratio with one token per few non-empty lines."""
    lines = [line for line in text.splitlines() if line.strip()]
    return char_ratio(text) + len(lines) // 3


_REGISTRY: Dict[str, Heuristic] = {}


def register(heuristic: Heuristic) -> Heuristic:
    """Add ``heuristic`` to the registry and return it."""
    if heuristic.name in _REGISTRY:
        raise ValueError(f"heuristic already registered: {heuristic.name}")
    _REGISTRY[heuristic.name] = heuristic
    return heuristic


def _bootstrap() -> None:
    register(Heuristic("heuristic-v1", "character ratio plus line bonus", line_aware))
    register(Heuristic("chars4", "one token per four characters", char_ratio))
    register(Heuristic("words", "word and punctuation pieces", word_piece))
    register(Heuristic("bytes4", "one token per four UTF-8 bytes", byte_bucket))


_bootstrap()


def names() -> List[str]:
    """Return registered heuristic names in sorted order."""
    return sorted(_REGISTRY)


def get(name: str) -> Heuristic:
    """Look up a heuristic by name, raising ``KeyError`` when absent."""
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown heuristic: {name}") from None


def describe() -> Iterable[str]:
    """Yield ``name - description`` lines for every registered heuristic."""
    for name in names():
        item = _REGISTRY[name]
        yield f"{item.name} - {item.description}"
