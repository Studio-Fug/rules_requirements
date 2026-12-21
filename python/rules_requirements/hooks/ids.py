# SPDX-License-Identifier: AGPL-3.0-or-later
"""One test case, one requirement: id checks shared by every hook.

A test case counts toward at most one requirement. The hooks only ever
*declare* ids: which requirement a case verifies is decided by attribution
alone, never by a hook. Since 0.4 no hook accepts several ids for one case:
a declaration naming two is a collection, import or compile error
(:class:`MultipleRequirementsError`, RR-E101). Evidence from elsewhere that
still names several ids (an older producer, a hand-written report) is
quarantined by attribution and counts for none of them.

Error codes printed by the hooks:

======== ==========================================================
RR-E101  One case names more than one id.
RR-E102  A raw ``requirement`` property bypassed the single-id API.
RR-E103  ``RR_VERIFIES`` was called outside a running test.
RR-E104  Malformed id: a comma, whitespace, or empty.
======== ==========================================================
"""

from __future__ import annotations

import re
import warnings
from typing import Any, Callable

from rules_requirements.util import dedupe

E_MULTIPLE = "RR-E101"
E_RAW_PROPERTY = "RR-E102"
E_OUTSIDE_TEST = "RR-E103"
E_MALFORMED = "RR-E104"

_SEPARATORS = re.compile(r"[,\s]+")  # what separates ids, so what makes a string not ONE id


class MultipleRequirementsError(ValueError):
    """RR-E101: a declaration names more than one requirement id for one test case.

    Raised by the hooks since 0.4, where 0.2 and 0.3 warned with
    :class:`MultipleRequirementsWarning` and recorded every id.
    """


class MultipleRequirementsWarning(DeprecationWarning):
    """A test case's evidence names more than one requirement id.

    No hook raises it since 0.4 (they raise :class:`MultipleRequirementsError`
    instead); ``rr wrap`` still prints its text for a Rust trace naming
    several ids. The class is kept so warning filters that name it keep
    resolving.
    """


def split_ids(value: Any) -> list[str]:
    """Every distinct id in ``value``: a string, or a list, tuple or set of them.

    A string is split on commas and whitespace, as ingest splits a declared
    ``requirement`` value from 0.3: ``"REQ-1 REQ-2"`` names two ids (before
    0.3 it was read as one malformed id). Empty parts are dropped.
    """
    if isinstance(value, (list, tuple, set, frozenset)):
        parts = [p for v in value for p in split_ids(v)]
    else:
        parts = [p for p in _SEPARATORS.split(str(value).strip()) if p]
    return dedupe(parts)


def inherited_ids(cls: Any, own_ids: Callable[[Any], list[str]]) -> list[tuple[Any, list[str]]]:
    """The ``(class, ids)`` declarations ``cls`` gets, nearest first: ONE scope.

    ``own_ids(klass)`` gives the ids ``klass`` declares itself (not inherited).
    A class that declares an id has that id: its bases' are replaced, nearest
    wins. A class that declares none gets those of every direct base, each
    resolved the same way, so two bases that no nearer class overrides form a
    single scope: if they name different ids the class names both (a
    multi-id declaration, an RR-E101 error), and never just the first
    one in the MRO. A class reached along several paths (a diamond) counts
    once, and a class that is a base of another contributing class is
    overridden by it (``class C(Sub, Base)`` with ``Sub(Base)``: ``Sub``'s).
    """
    memo: dict[int, list[tuple[Any, list[str]]]] = {}

    def walk(klass: Any) -> list[tuple[Any, list[str]]]:
        key = id(klass)
        if key not in memo:
            memo[key] = []  # a guard; class graphs are acyclic
            own = own_ids(klass)
            found: list[tuple[Any, list[str]]] = [(klass, own)] if own else []
            if not own:
                for base in getattr(klass, "__bases__", ()) or ():
                    found.extend(pair for pair in walk(base) if all(pair[0] is not f[0] for f in found))
            memo[key] = found
        return memo[key]

    found = walk(cls)
    return [
        (klass, ids)
        for klass, ids in found
        if not any(other is not klass and _is_subclass(other, klass) for other, _ in found)
    ]


def _is_subclass(a: Any, b: Any) -> bool:
    try:
        return issubclass(a, b)
    except TypeError:
        return False


def check_id(value: Any, where: str = "requirement") -> str:
    """``value`` if it is exactly one well-formed id, else ValueError.

    A list or tuple is RR-E101 (one case, one requirement); a string with a
    comma or whitespace in it, or an empty one, is RR-E104. Anything else is
    a TypeError.
    """
    if isinstance(value, (list, tuple, set, frozenset)):
        raise ValueError(
            f"{where}: expected ONE requirement id, got {list(value)!r}; "
            f"a test case verifies at most one requirement [{E_MULTIPLE}]"
        )
    if not isinstance(value, str):
        raise TypeError(f"{where}: expected a requirement id string, got {type(value).__name__}")
    if not value.strip() or _SEPARATORS.search(value):
        raise ValueError(
            f"{where}: {value!r} is not ONE requirement id (no commas, whitespace or empty ids) [{E_MALFORMED}]"
        )
    return value


def multiple_message(subject: str, ids: list[str]) -> str:
    """``rr: <subject> names A, B; a test case verifies at most one requirement [RR-E101]``."""
    return f"rr: {subject} names {', '.join(ids)}; a test case verifies at most one requirement [{E_MULTIPLE}]"


def multiple_error(subject: str, ids: list[str]) -> MultipleRequirementsError:
    """The error for ``subject`` declaring several ``ids`` for one test case."""
    return MultipleRequirementsError(multiple_message(subject, ids))


def multiple_warning(subject: str, ids: list[str]) -> MultipleRequirementsWarning:
    """The warning for evidence of ``subject`` that names several ``ids``."""
    return MultipleRequirementsWarning(
        multiple_message(subject, ids) + ". The case is quarantined and counts for none of them "
        "(each reads INVALID). Split the test, or keep one id."
    )


def warn_multiple(subject: str, ids: list[str], stacklevel: int = 2) -> None:
    """Warn that evidence of ``subject`` names several ``ids`` for one test case.

    ``stacklevel`` is as for :func:`warnings.warn` called by the caller of
    ``warn_multiple`` (2: the caller's caller).
    """
    warnings.warn(multiple_warning(subject, ids), stacklevel=stacklevel + 1)
