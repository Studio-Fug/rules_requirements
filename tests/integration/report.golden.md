# rules_requirements hook integration

**0/1** user needs validated · **4/6** requirements verified (1 under-verified, 1 failed, 0 invalid, 0 incomplete, 0 unverified) · **1/1** risks mitigated · 12 test cases (8 owned, 4 unowned, 0 quarantined) · 2 gaps

_attribution: model · lock: none (sets not pinned)_

## User needs — validation

| ID | Need | Requirements | Status |
|---|---|---|---|
| UN-1 | Trace tests in every supported framework | REQ-1, REQ-2, REQ-3, REQ-4, REQ-5, REQ-6 | ❌ FAILED |

## Requirements — verification

| ID | Requirement | Traces | Demands | Evidence | Status |
|---|---|---|---|---|---|
| REQ-1 | pytest markers are traced | satisfies UN-1; implements MIT-1 | simulation | set 1/1 passed<br>✓ tests.integration.test_pytest_hook::test_marker_is_traced [simulation] | ✅ VERIFIED |
| REQ-2 | unittest decorators are traced | satisfies UN-1; implements MIT-1 | simulation | set 1/1 passed<br>✓ unittest_hook_test.UnittestHook::test_decorator_is_traced [simulation] | ✅ VERIFIED |
| REQ-3 | googletest RR_VERIFIES is traced | satisfies UN-1; implements MIT-1 | sil | set 2/2 passed<br>✓ GtestHook::SecondIdFailsTheTest [simulation]<br>✓ GtestHook::VerifiesIsTraced [sil] | ✅ VERIFIED |
| REQ-4 | Rust rr::verifies! is traced | satisfies UN-1; implements MIT-1 | sil | set 2/2 passed<br>✓ rust_hook_test::second_id_panics [simulation]<br>✓ rust_hook_test::verifies_is_traced [sil] | ✅ VERIFIED |
| REQ-5 | A failing test marks its requirement FAILED | satisfies UN-1 | simulation | set 0/1 passed · 1 failed<br>✗ unittest_hook_test.UnittestHook::test_failure_is_recorded [simulation] | ❌ FAILED |
| REQ-6 | Hardware-only requirement stays under-verified without a bench | satisfies UN-1 | hil | set 1/1 passed<br>✓ tests.integration.test_pytest_hook::test_hardware_requirement_in_simulation [simulation] | 🟠 UNDER-VERIFIED |

## Risks — control

| ID | Risk | Severity × likelihood | Mitigations | Status |
|---|---|---|---|---|
| RISK-1 | A hook silently drops traces, so the report over-claims coverage | high × possible | MIT-1 | ✅ MITIGATED |

## Mitigations — risk control measures

| ID | Mitigation | Type | Mitigates | Implemented by | Status |
|---|---|---|---|---|---|
| MIT-1 | Golden report over all hooks | protective | RISK-1 | REQ-1, REQ-2, REQ-3, REQ-4 | ✅ VERIFIED |

## Test methods

| ID | Method | Level | Used by |
|---|---|---|---|
| TM-1 | Bench run on real hardware | hil | REQ-6 |

## Verification sets

Each entity's set: the cases it owns, the cases it expects (literal selectors, the lock) and every quarantined case that names it. It is verified only when the whole set passed together.

### REQ-1 — ✅ VERIFIED

set 1/1 passed

| Case | State | Level | Via | Selector | Note |
|---|---|---|---|---|---|
| //tests/integration:pytest_hook_test#tests.integration.test_pytest_hook::test_marker_is_traced | passed | simulation | model | tests.integration.test_pytest_hook::test_marker_is_traced |  |

### REQ-2 — ✅ VERIFIED

set 1/1 passed

| Case | State | Level | Via | Selector | Note |
|---|---|---|---|---|---|
| //tests/integration:unittest_hook_test#unittest_hook_test.UnittestHook::test_decorator_is_traced | passed | simulation | model | unittest_hook_test.UnittestHook::test_decorator_is_traced |  |

### REQ-3 — ✅ VERIFIED

set 2/2 passed

| Case | State | Level | Via | Selector | Note |
|---|---|---|---|---|---|
| //tests/integration:gtest_hook_test#GtestHook::SecondIdFailsTheTest | passed | simulation | model | GtestHook::SecondIdFailsTheTest |  |
| //tests/integration:gtest_hook_test#GtestHook::VerifiesIsTraced | passed | sil | model | GtestHook::VerifiesIsTraced |  |

### REQ-4 — ✅ VERIFIED

set 2/2 passed

| Case | State | Level | Via | Selector | Note |
|---|---|---|---|---|---|
| //tests/integration:rust_hook_test#rust_hook_test::second_id_panics | passed | simulation | model | rust_hook_test::second_id_panics |  |
| //tests/integration:rust_hook_test#rust_hook_test::verifies_is_traced | passed | sil | model | rust_hook_test::verifies_is_traced |  |

### REQ-5 — ❌ FAILED

set 0/1 passed · 1 failed

| Case | State | Level | Via | Selector | Note |
|---|---|---|---|---|---|
| //tests/integration:unittest_hook_test#unittest_hook_test.UnittestHook::test_failure_is_recorded | failed | simulation | model | unittest_hook_test.UnittestHook::test_failure_is_recorded |  |

### REQ-6 — 🟠 UNDER-VERIFIED

set 1/1 passed

| Case | State | Level | Via | Selector | Note |
|---|---|---|---|---|---|
| //tests/integration:pytest_hook_test#tests.integration.test_pytest_hook::test_hardware_requirement_in_simulation | passed | simulation | model | tests.integration.test_pytest_hook::test_hardware_requirement_in_simulation |  |

## Case attribution

| Target | Cases | Owned | Quarantined | Unowned | Owners |
|---|---|---|---|---|---|
| //tests/integration:gtest_hook_test | 3 | 2 | 0 | 1 | REQ-3 |
| //tests/integration:pytest_hook_test | 2 | 2 | 0 | 0 | REQ-1, REQ-6 |
| //tests/integration:rust_hook_test | 5 | 2 | 0 | 3 | REQ-4 |
| //tests/integration:unittest_hook_test | 2 | 2 | 0 | 0 | REQ-2, REQ-5 |

Unowned cases (the granularity backlog: claim each for one entity, or leave it unowned):

- `//tests/integration:gtest_hook_test`: `GtestHook::UntracedTestHasNoIds` (passed)
- `//tests/integration:rust_hook_test`: `rust_hook_test::id_list_panics` (passed), `rust_hook_test::ignored_test` (skipped), `rust_hook_test::trace_line_is_json` (passed)

## Gaps

| Kind | Entity | Route | Detail |
|---|---|---|---|
| failed | REQ-5 | autonomous | failing evidence: unittest_hook_test.UnittestHook::test_failure_is_recorded |
| under-verified | REQ-6 | human-gate | demands hil, best passing evidence is simulation |
