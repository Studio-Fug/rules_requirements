# SPDX-License-Identifier: AGPL-3.0-or-later
"""Traceability for plain :mod:`unittest` suites.

Decorate tests (or whole ``TestCase`` classes) with
:func:`rules_requirements.rr.verifies`::

    import unittest
    from rules_requirements import rr

    class ThermostatTest(unittest.TestCase):
        @rr.verifies("REQ-3", level="simulation")
        def test_rejects_setpoint_above_limit(self): ...

    if __name__ == "__main__":
        rr.unittest_main()

:func:`main` runs the module's tests (or discovers under a directory) with a
result collector that writes JUnit XML — with ``requirement`` / ``level``
properties, and ``rr.file`` (the test's source file) — to ``$XML_OUTPUT_FILE``
(Bazel) or ``--junit-xml PATH``. The nearest declaration wins: a method's
decorator replaces its class's. A class or module fixture error
(``setUpClass``) and a failing subtest carry the same single id as their
test. A test class that gets different ids from sibling base classes names
two ids for one case: :func:`run` refuses the suite (RR-E101) before running
any test, and :func:`main` exits 4. The same decorators are honoured when
pytest collects the ``TestCase``.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
import traceback
import unittest
from typing import Any, Iterator

from rules_requirements.hooks.ids import MultipleRequirementsError, inherited_ids, multiple_message, split_ids
from rules_requirements.hooks.junit_writer import JUnitWriter, source_file


def trace_of(test: unittest.TestCase) -> Any:
    """``{"ids", "level", "artifact"}`` declared for ``test``: nearest wins.

    The method's ``@rr.verifies`` replaces its class's (and a subclass's
    replaces its base class's): ``ids`` is one id, or none; several only when
    base classes that no nearer class overrides (one scope,
    :func:`class_ids`) name different ids, which :func:`run` refuses
    (RR-E101) rather than resolve by MRO order. The nearest declaration
    naming a level wins, and artifact keys resolve nearest-first.
    """
    method = getattr(test, getattr(test, "_testMethodName", ""), None)
    method = getattr(method, "__func__", method)
    sources = [klass for klass, _ in inherited_ids(type(test), _own_ids)]
    ids: list[str] = list((getattr(method, "__rr__", None) or {}).get("ids", ()))
    ids = ids or list(dict.fromkeys(i for klass in sources for i in _own_ids(klass)))
    level = ""
    artifact: dict[str, str] = {}
    for holder in (method, *sources, type(test)):
        rr = getattr(holder, "__rr__", None) or {}
        level = level or rr.get("level", "")
        for k, v in (rr.get("artifact") or {}).items():
            artifact.setdefault(k, v)
    return {"ids": list(dict.fromkeys(ids)), "level": level, "artifact": artifact}


def _own_ids(obj: Any) -> list[str]:
    """The ids of ``@rr.verifies`` on ``obj`` itself (not inherited from a base class)."""
    try:
        own = vars(obj).get("__rr__")
    except TypeError:  # no __dict__
        return []
    return split_ids(list(own.get("ids", ()))) if isinstance(own, dict) else []


def class_ids(cls: Any) -> list[str]:
    """The ids ``cls`` declares or inherits through ``@rr.verifies``.

    Its own declaration replaces its bases'; with none, every base that no
    nearer class overrides counts, so sibling bases naming different ids
    give several ids (an RR-E101 error in :func:`run`), never the first in the MRO.
    """
    return list(dict.fromkeys(i for _, ids in inherited_ids(cls, _own_ids) for i in ids))


def _inherited_error(cls: Any) -> str | None:
    """The RR-E101 message if ``cls`` gets different ids from several sibling bases."""
    sources = inherited_ids(cls, _own_ids)
    ids = list(dict.fromkeys(i for _, own in sources for i in own))
    if len(sources) < 2 or len(ids) < 2:
        return None
    names = ", ".join(getattr(k, "__qualname__", str(k)) for k, _ in sources)
    return multiple_message(f"{cls.__module__}.{cls.__qualname__}: inherited from {names}", ids)


def _tests(suite: Any) -> Iterator[Any]:
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from _tests(test)
        else:
            yield test


def check_suite(suite: unittest.TestSuite) -> None:
    """Raise :class:`~rules_requirements.hooks.ids.MultipleRequirementsError`
    (RR-E101) if any test class in ``suite`` names two ids for one case."""
    errors: dict[int, str] = {}
    for test in _tests(suite):
        cls = type(test)
        if not isinstance(test, unittest.TestCase) or id(cls) in errors:
            continue
        if len(trace_of(test)["ids"]) > 1:  # a method's own id replaces its bases'
            errors[id(cls)] = _inherited_error(cls) or ""
    found = [e for e in errors.values() if e]
    if found:
        raise MultipleRequirementsError("\n".join(found))


def _test_file(obj: Any) -> str:
    """The workspace-relative source file defining ``obj`` (a class or module), or ``""``."""
    module = sys.modules.get(obj.__module__ if isinstance(obj, type) else getattr(obj, "__name__", ""))
    return source_file(getattr(module, "__file__", "") or "")


def _module_name(module: str) -> str:
    if module == "__main__":  # run as a script: name the module after its file
        main_file = getattr(sys.modules.get("__main__"), "__file__", "") or ""
        return os.path.splitext(os.path.basename(main_file))[0] or module
    return module


_HOLDER = re.compile(r"^(?P<fixture>\w+) \((?P<path>[^()]+)\)$")


def _holder_trace(description: str) -> tuple[str, str, Any]:
    """(name, classname, trace) for a class/module fixture error.

    unittest reports ``setUpClass`` / ``setUpModule`` failures as an
    ``_ErrorHolder`` whose description is e.g. ``"setUpClass (pkg.mod.Cls)"``;
    the class's ``@rr.verifies`` id still applies to that failure.
    """
    m = _HOLDER.match(description or "")
    if not m:
        return description or "fixture", "", {"ids": [], "level": "", "artifact": {}}
    path = m.group("path")
    module, _, attr = path.rpartition(".")
    owner: Any = sys.modules.get(path)
    if owner is None:  # "pkg.mod.Outer.Inner": find the longest importable module prefix
        parts = path.split(".")
        for i in range(len(parts) - 1, 0, -1):
            obj: Any = sys.modules.get(".".join(parts[:i]))
            for name in parts[i:]:
                obj = getattr(obj, name, None)
            if obj is not None:
                owner, module, attr = obj, ".".join(parts[:i]), ".".join(parts[i:])
                break
    rr = getattr(owner, "__rr__", None) or {}
    trace = {
        "ids": class_ids(owner) if isinstance(owner, type) else list(rr.get("ids", [])),
        "level": rr.get("level", ""),
        "artifact": dict(rr.get("artifact") or {}),
        "file": _test_file(owner) if owner is not None else "",
    }
    classname = f"{_module_name(module)}.{attr}" if module else _module_name(path)
    return m.group("fixture"), classname, trace


class JUnitResult(unittest.TextTestResult):
    """Collects every outcome into a :class:`JUnitWriter`."""

    def __init__(self, stream: Any, descriptions: bool, verbosity: int, writer: JUnitWriter):
        super().__init__(stream, descriptions, verbosity)
        self.writer = writer
        self._start: float | None = None
        self._failed_subtests: list[tuple[str, str]] = []  # (status, label) of the running test's
        self._own_outcome = False  # whether the running test recorded a result under its own key

    def startTest(self, test: unittest.TestCase) -> None:  # noqa: N802
        self._start = time.monotonic()
        self._failed_subtests, self._own_outcome = [], False
        super().startTest(test)

    def stopTest(self, test: unittest.TestCase) -> None:  # noqa: N802
        # unittest reports no outcome for a test itself once one of its
        # subtests failed: record one under the test's own key, so the key
        # reads failed, not missing, in the runs where a subtest fails.
        if self._failed_subtests and not self._own_outcome and isinstance(test, unittest.TestCase):
            status = "failed" if any(st == "failed" for st, _ in self._failed_subtests) else "error"
            labels = ", ".join(label for _, label in self._failed_subtests)
            self._record(test, status, f"subtest(s) failed: {labels}")
        super().stopTest(test)

    def _record(self, test: Any, status: str, message: str = "", name: str = "") -> None:
        if isinstance(test, unittest.TestCase):
            tr: Any = trace_of(test)
            name = name or test._testMethodName
            classname = f"{_module_name(type(test).__module__)}.{type(test).__qualname__}"
            self._own_outcome = self._own_outcome or name == test._testMethodName
            file = _test_file(type(test))
        else:  # a class/module fixture error
            name, classname, tr = _holder_trace(getattr(test, "description", str(test)))
            file = tr.get("file", "")
        self.writer._append(
            name,
            tr["ids"],
            status=status,
            message=message,
            duration=(time.monotonic() - self._start) if self._start is not None else 0.0,
            level=tr["level"],
            artifact=tr["artifact"],
            classname=classname,
            file=file,
        )

    def addSuccess(self, test: unittest.TestCase) -> None:  # noqa: N802
        super().addSuccess(test)
        self._record(test, "passed")

    def addFailure(self, test: unittest.TestCase, err: Any) -> None:  # noqa: N802
        super().addFailure(test, err)
        self._record(test, "failed", "".join(traceback.format_exception(*err)))

    def addError(self, test: unittest.TestCase, err: Any) -> None:  # noqa: N802
        super().addError(test, err)
        self._record(test, "error", "".join(traceback.format_exception(*err)))

    def addSubTest(self, test: unittest.TestCase, subtest: Any, err: Any) -> None:  # noqa: N802
        super().addSubTest(test, subtest, err)
        if err is not None:  # a failing subtest fails its test; passing ones are not reported
            status = "failed" if issubclass(err[0], test.failureException) else "error"
            label = subtest._subDescription() if hasattr(subtest, "_subDescription") else str(subtest)
            self._failed_subtests.append((status, label))
            self._record(
                test, status, "".join(traceback.format_exception(*err)), name=f"{test._testMethodName} {label}"
            )

    def addSkip(self, test: unittest.TestCase, reason: str) -> None:  # noqa: N802
        super().addSkip(test, reason)
        self._record(test, "skipped", reason)

    def addExpectedFailure(self, test: unittest.TestCase, err: Any) -> None:  # noqa: N802
        # A test documenting a known defect is not evidence the requirement holds.
        super().addExpectedFailure(test, err)
        self._record(test, "skipped", "expected failure")

    def addUnexpectedSuccess(self, test: unittest.TestCase) -> None:  # noqa: N802
        super().addUnexpectedSuccess(test)
        self._record(test, "failed", "unexpected success")


def run(suite: unittest.TestSuite, junit_xml: str = "", suite_name: str = "unittest", verbosity: int = 2) -> bool:
    """Run ``suite``; write JUnit to ``junit_xml`` (or ``$XML_OUTPUT_FILE``).

    Raises :class:`~rules_requirements.hooks.ids.MultipleRequirementsError`
    (RR-E101), running nothing, if a test class names two ids for one case.
    """
    check_suite(suite)
    writer = JUnitWriter(suite_name, default_level="", file="")
    runner = unittest.TextTestRunner(
        stream=sys.stderr,
        verbosity=verbosity,
        resultclass=lambda s, d, v: JUnitResult(s, d, v, writer),  # type: ignore[arg-type]
    )
    result = runner.run(suite)
    path = junit_xml or os.environ.get("XML_OUTPUT_FILE", "")
    if path:
        writer.write(path)
    return result.wasSuccessful()


def main(module: str | None = "__main__", argv: list[str] | None = None) -> int:
    """Entry point: run a module's tests, or ``--discover DIR``."""
    parser = argparse.ArgumentParser(description="unittest with traceability JUnit output")
    parser.add_argument("--junit-xml", default="")
    parser.add_argument("--discover", default="", help="discover tests under this directory")
    parser.add_argument("--pattern", default="test*.py")
    parser.add_argument("-q", "--quiet", action="store_true")
    args, rest = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    loader = unittest.TestLoader()
    if args.discover:
        suite = loader.discover(args.discover, pattern=args.pattern)
        name = os.path.basename(os.path.abspath(args.discover))
    else:
        mod = sys.modules[module or "__main__"]
        suite = loader.loadTestsFromNames(rest, mod) if rest else loader.loadTestsFromModule(mod)
        name = os.path.splitext(os.path.basename(getattr(mod, "__file__", "") or "unittest"))[0]
    try:
        ok = run(suite, args.junit_xml, name, 1 if args.quiet else 2)
    except MultipleRequirementsError as exc:
        print(exc, file=sys.stderr)
        return 4
    return 0 if ok else 1
