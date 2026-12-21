# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the hooks declare for the integration evidence.

A test case verifies at most one requirement, and since 0.4 no hook can
write two: a second id fails the test (googletest, Rust) instead. The guard
cases that provoke that on purpose (``GtestHook::SecondIdFailsTheTest``,
``rust_hook_test::second_id_panics``) declare their first id alone; no case
declares more than one. A target-scope ``exit-status`` case
(``leaky_wrapped_test`` passes its only test, then exits 1) declares no id
at all, while the passing case keeps its own one.
"""

import sys

from rules_requirements import ingest

FIRST_ID_ONLY = {
    "rust_hook_test::second_id_panics": ("REQ-4",),
    "GtestHook::SecondIdFailsTheTest": ("REQ-3",),
}


def check(ok: bool, what: str) -> None:
    if not ok:
        raise SystemExit(f"declared_ids_check: {what}")


def main(argv: list) -> int:
    cases = {f"{c.classname}::{c.name}" if c.classname else c.name: c for c in ingest.collect(argv).cases}
    for name, ids in FIRST_ID_ONLY.items():
        check(name in cases, f"{name} is missing from the evidence ({sorted(cases)})")
        got = cases[name].declared
        check(got == ids, f"{name} declares {list(got)}, expected its first id alone: {list(ids)}")
        check(cases[name].status == "passed", f"{name} is {cases[name].status}: its guard did not fire")
    for name, case in cases.items():
        check(len(case.declared) <= 1, f"{name} declares {list(case.declared)}: more than one id")
        if case.name == "exit-status":
            check(not case.declared, f"{name}: a target-scope exit-status case declares no requirement")
            check(case.properties.get("rr.scope") == "target", f"{name} is not target-scope: {case.properties}")
    exits = [c for c in cases.values() if c.name == "exit-status"]
    check(len(exits) == 1, f"expected one exit-status case (leaky_wrapped_test), got {len(exits)}")
    leaky = [c for c in cases.values() if c.name == "passes" and c.classname == "leaky"]
    check(len(leaky) == 1 and leaky[0].declared == ("REQ-1",), f"leaky::passes: {leaky}")
    check(leaky[0].status == "passed", f"leaky::passes is {leaky[0].status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
