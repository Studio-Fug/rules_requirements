# SPDX-License-Identifier: AGPL-3.0-or-later
"""The in-code traceability API: ``from rules_requirements import rr``.

``@rr.verifies(...)`` marks a test (function, method or ``TestCase`` class)
as verifying entities; ``@rr.implements(...)`` marks production code as
implementing them. Both are no-ops at runtime apart from recording metadata,
and both are recognised by the source scanner — as is the comment form
``# @rr(REQ-1): description``.
"""

from __future__ import annotations

import os
import re
from typing import Any, Callable, TypeVar

from rules_requirements.hooks.ids import E_MULTIPLE, MultipleRequirementsError, check_id, multiple_error, split_ids
from rules_requirements.hooks.junit_writer import JUnitWriter  # noqa: F401 (re-export)

F = TypeVar("F", bound=Callable[..., Any])


def _ids(ids: tuple[Any, ...]) -> list[str]:
    out: list[str] = []
    for i in ids:
        if isinstance(i, (list, tuple, set)):
            out.extend(str(x).strip() for x in i)
        else:
            out.extend(re.split(r"[,\s]+", str(i)))
    return [i for i in out if i]


def _one_id(value: Any) -> str:
    """``value`` if it is ONE well-formed id; RR-E101 if it names several."""
    named = split_ids(value) if isinstance(value, (str, list, tuple, set, frozenset)) else []
    if len(named) > 1:
        raise multiple_error("rr.verifies", named)
    # One id however it is spelled (padded, a one-element list), as for the
    # pytest marker and JUnitWriter; anything else is malformed (RR-E104).
    return check_id(named[0] if named else value, "rr.verifies")


def _reading_old_tree() -> bool:
    """True inside ``rr migrate apply --stage tags``'s collection check
    (:mod:`rules_requirements.collect_check` sets ``RR_COLLECT_DUMP``): the
    one place a pre-0.4 tree that names several ids must still import, so the
    codemod can read what it is about to rewrite. Nothing there runs a test
    or writes evidence."""
    return bool(os.environ.get("RR_COLLECT_DUMP"))


def verifies(
    requirement: str, /, *more: str, level: str = "", artifact: dict[str, str] | None = None
) -> Callable[[F], F]:
    """Declare that the decorated test verifies the ONE requirement ``requirement`` at ``level``.

    The id is a declared tag; which requirement the case verifies is decided
    by attribution. The nearest declaration wins: a method's decorator
    replaces its class's, and a subclass's replaces its base class's (the
    level and artifact keys are still inherited when the nearer declaration
    does not set them).

    A test case verifies at most one requirement, so naming several is an
    error when the module is imported: a second positional id is a
    ``TypeError``; one string naming several (``"REQ-1, REQ-2"``) or a
    stacked decorator naming a different id is a
    :class:`~rules_requirements.hooks.ids.MultipleRequirementsError`
    (a ``ValueError``, RR-E101). Stacking the same id again is allowed.
    """
    legacy = _reading_old_tree()
    if more and not legacy:
        raise TypeError(
            f"rr.verifies() takes one requirement id, got {1 + len(more)}; "
            f"a test case verifies at most one requirement [{E_MULTIPLE}]"
        )
    named = split_ids([requirement, *more]) if legacy else [_one_id(requirement)]

    def deco(obj: F) -> F:
        prev = getattr(obj, "__rr__", None) or {}
        # Only the object's own declaration (a stacked decorator) is the same
        # scope: a subclass's id replaces its base class's (nearest wins).
        try:
            own = vars(obj).get("__rr__") or {}
        except TypeError:  # no __dict__
            own = prev
        before = split_ids(list(own.get("ids", [])))
        if before and before != named and not legacy:
            name = getattr(obj, "__qualname__", obj)
            raise MultipleRequirementsError(f"rr.verifies: {name} already verifies {', '.join(before)} [{E_MULTIPLE}]")
        obj.__rr__ = {  # type: ignore[attr-defined]
            # This object's own declaration only (in a pre-0.4 tree read by
            # the collection check: every id its stacked decorators name).
            "ids": split_ids(before + named) if legacy else named,
            "level": (level or prev.get("level", "")).lower(),
            "artifact": {**(prev.get("artifact") or {}), **(artifact or {})},
        }
        return obj

    return deco


def implements(*ids: Any) -> Callable[[F], F]:
    """Declare that the decorated function/class implements ``ids``."""

    def deco(obj: F) -> F:
        obj.__rr_implements__ = _ids(ids)  # type: ignore[attr-defined]
        return obj

    return deco


def unittest_main(module: str = "__main__") -> None:
    """``unittest.main()`` replacement that writes traceability JUnit."""
    from rules_requirements.hooks.unittest import main

    raise SystemExit(main(module))
