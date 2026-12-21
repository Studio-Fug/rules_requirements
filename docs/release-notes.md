# Release notes

This page is the detailed record of each release. `CHANGELOG.md` at the
repository root summarises each version in a few lines and links here.

## 0.4.0 (2026-12-21)

**Strict.** 0.3 made a test case verify at most one requirement and
quarantined anything else; 0.4 makes the other forms impossible to write.
Every hook refuses a declaration naming two ids — at collection, import or
compile time, or by failing the test — and the model is the default record
of which case verifies what: `attribution: model` is the default, and
`hybrid` is an explicit, warned transition. The deprecated 0.3 aliases and
views are gone.

A project that finished {doc}`guides/migrating-to-per-case` (model mode,
single-id tags, `{target, cases}` claims) bumps the pin and changes nothing
else. The [upgrade guide](#upgrade-guide-0-4) below covers the rest.

### Changed

- **`config.attribution` defaults to `model`** ({ref}`attribution-modes`). A
  case no claim selects is unowned, whatever its tag (`unclaimed-tag`).
  `attribution: hybrid` still works, but only when written, and raises the
  new configurable rule **`hybrid-mode`** (a warning; `--strict` escalates
  it; JUnit family `claims`). *Who notices:* a 0.3 model without an
  `attribution` key whose tags owned cases no claim covers: those cases
  become unowned, and their requirements read UNVERIFIED or INCOMPLETE.
  *Do:* `rr migrate apply --stage model`, which on 0.4 still reads such a
  model as hybrid (so the owner table it proves unchanged is 0.3's), or
  write `attribution: hybrid` for now.
- **`bare-target-reference` and `multi-verifies-annotation` default to
  `error`** ({ref}`rules`). A 0.2 claim form (a bare label, `{target}`,
  `{target, level}`) fails `rr validate`, `<model>_test` and `rr report`
  (exit 2); a *verifies* annotation naming several ids fails `rr scan`,
  `rr check-annotations` and `rr report --scan`. `config.rules:
  {<rule>: warning}` relaxes either. `rr migrate plan` and `rr migrate
  apply` still load a model with 0.2 claim forms.
- **Multi-id authoring is an error in every hook**
  ({ref}`multi-id-deprecation`):
  - pytest: a marker naming several ids (or several markers at one scope, a
    marker and `@rr.verifies` on one function or class, sibling base classes
    or a `pytest.param` mark naming different ids) raises
    `pytest.UsageError("rr: <nodeid>: marker names PR-13, PR-29; a test
    case verifies at most one requirement [RR-E101]")` at collection, one
    line per declaration: pytest exits 4 and runs nothing.
  - `@rr.verifies`: a second positional id is a `TypeError`; one string
    naming several ids, or a decorator stacked on a definition that already
    verifies a different id, is a `MultipleRequirementsError` (a
    `ValueError`: `rr.verifies: test_x already verifies PR-4 [RR-E101]`).
    The same id stacked again is allowed, and one id may be padded or a
    one-element list, as for the pytest marker.
  - unittest (`rr.unittest_main()`, `hooks.unittest.run`): a test that gets
    different ids from sibling base classes (no id of its own) is a
    `MultipleRequirementsError` before any test runs; `main()` prints it and
    returns 4. pytest refuses the same case at collection.
  - `JUnitWriter`: a list naming several ids raises
    `MultipleRequirementsError` and records nothing. A list naming one id is
    still accepted, with a `DeprecationWarning`.
  - googletest: `RR_VERIFIES(id)` takes one argument (two no longer compile).
    A list (`"A, B"`) or a second, different id in one test fails the test
    (`ADD_FAILURE`, RR-E101) and records nothing more; an empty id is
    RR-E104; the same id again is a no-op. Called where no test runs —
    `SetUpTestSuite`, an `Environment`, `main` — it fails with RR-E103 and
    records nothing (0.3 recorded a suite-level property that no case
    inherited).
  - Rust: `verifies!` has two arms, `verifies!(id)` and
    `verifies!(id; level = l)`, so two ids do not compile. A list, or a
    second, different id in one test (where libtest runs it on a thread of
    its own, as it normally does), panics (`rr::verifies!(B): test already
    verifies A [RR-E101]`), which fails the test. `rr::trace_line` takes one
    id: `trace_line(test, id, level)`.
  - node:test: a case whose raw diagnostics name several ids is written as
    failed with the RR-E101 message and no `requirement` property, and
    `rr_node_test` exits 1 (0.3 wrote every id and warned).
    `verifies(t, id)` already threw.

  Evidence that names several ids anyway (an older hook, hand-written JUnit,
  another tool) is still quarantined, as in 0.3. `rr migrate apply --stage
  tags` still reads a tree that names several ids, to rewrite it: its
  collection check runs without the JUnit hook, and `@rr.verifies` accepts
  several ids while `RR_COLLECT_DUMP` is set.
- **`TestCase.requirements` assignment** raises `AttributeError` (see
  *Removed*), so a third-party ingestor written for 0.2 fails loudly instead
  of setting an attribute nothing reads.

### Added

- `rules_requirements.hooks.ids.MultipleRequirementsError` (a `ValueError`),
  `multiple_message()` and `multiple_error()`.
- The `hybrid-mode` rule, and `default` values for `config.attribution` and
  the new rule defaults in `schema/rules_requirements.schema.json`.
- The JSON report's `cases` rows carry `message` (the first line, at most 300
  characters) for a failed or error case: what `evidence[]` entries held.

### Removed

- `TestCase.requirements` (the constructor keyword, the property and its
  setter) and `Evidence.for_id`: use `TestCase.declared`, and
  `Attribution.members_of()` / `matrix.verdicts[id].evidence` for an
  entity's cases.
- The JSON report's per-entity `evidence` array (the 0.2 view of the owned
  members). Read the owned `members` (`case`, `target`, `state`, `level`,
  `stale`) and the `cases` rows. The Markdown and HTML reports are
  unchanged. `rr check-report` still checks `evidence` in a 0.3 report.
- The `untraced-failure` gap; `unattributed-failure`, added in 0.3, is the
  one gap for a failure no entity owns.
- No hook issues `MultipleRequirementsWarning` any more. The class stays, so
  a warning filter naming it keeps working.

(upgrade-guide-0-4)=
### Upgrade guide

{ref}`what-0-4-changes` in the migration guide. In short:

1. A project in model mode — `attribution: model` written, single-id tags,
   `{target, cases}` (or `whole: true` with a reason) claims — bumps the pin
   (`bazel_dep(name = "rules_requirements", version = "0.4.0")`, `pip
   install rules_requirements==0.4.0`) and is done. A project that never
   wrote the key but never relied on a tag owning a case is in the same
   position.
2. A model relying on 0.3's hybrid default: run `rr migrate apply --stage
   model` (on 0.3 or 0.4) and set `sets_lock`; or write `attribution:
   hybrid` and accept the `hybrid-mode` warning until you do.
3. Convert 0.2 claim forms and multi-id *verifies* annotations, or relax
   `bare-target-reference` / `multi-verifies-annotation` to `warning`.
4. Split or retag any test that still names two ids; on 0.4 it fails before
   it can produce evidence. Python code reading `TestCase.requirements`,
   `Evidence.for_id` or a report's `evidence` array moves to `declared`,
   `members_of()` and `members`.

## 0.3.0 (2026-10-05)

**One owner per test case.** A test case verifies at most one requirement; a
set of test cases may together verify one; and the tool is built so that one
test case *cannot* verify two ({doc}`one-test-case-one-requirement`).
Ownership is decided in one function, `attribution.attribute()`, from the
model's claims and the evidence's declared tags; ambiguity quarantines the
case (it owns nothing, every entity it names reads INVALID, `rr report` exits
3); and `rr check-report` re-proves the partition from a published JSON
report alone.

This is the semantic release that 0.2 prepared: verdicts change, on purpose.
Projects that followed {doc}`guides/migrating-to-per-case` on 0.2 (single-id
tags, decided owners) bump the pin, fix the targets two requirements still
share, and keep the default `attribution: hybrid`; the guide's second half
then moves them to `attribution: model` with a lock. The
[thermostat example](https://github.com/Studio-Fug/rules_requirements/tree/main/examples/thermostat)
shows the end state.

### Added

- **Claims in the model** ({ref}`claims`). `verified_by` on requirements and
  mitigations, and the new `validated_by` on user needs, take items
  `{target, cases: [selector, ...]}` or `{target, whole: true, reason}`, with
  an optional `level`. Selectors match whole case paths, with `*` as the only
  wildcard (`\*` and `\\` escape; `?`, `[` and `]` are literal, so pytest ids
  work). Labels are compared in one spelling (`@@//p:n`, `@//p:n`,
  `@<config.main_repo>//p:n`, `//p`, canonical `+`/`~` module names).
  `verified_by` on mitigations and `validated_by` on user needs share the
  requirements' claim namespace.
- **`config` keys** `attribution` (`hybrid` | `model`), `main_repo`,
  `sets_lock`, `flaky` (`accept` | `flag` | `under-verify` | `fail`),
  `set_consistency` (`off` | `warn` | `enforce`) and `variants` ({ref}`config-reference`).
- **Validation of claims** ({ref}`rules`): `shared-case` (two entities can
  select one case; decided exactly, with an example case path), the same
  check across a `variants` group (`same-code-multiple-owners`),
  `bad-selector`, `bad-target`, `lock-invalid`, `lock-owner-changed`, and
  with `rr validate --known-targets FILE`, `unknown-target`. These are hard
  errors that no `config.rules` entry can turn off. New configurable rules:
  `bare-target-reference`, `whole-target-reference`, `coarse-claim`,
  `glob-selector`, `redundant-selector`, `tag-mismatch`, `unclaimed-tag`,
  `suite-level-requirement`, `duplicate-case`, `level-mismatch`,
  `same-path-multiple-owners`, `parent-with-claims`,
  `multi-verifies-annotation` (raised by `rr scan`, `rr check-annotations`
  and `rr report --scan`; `rr scan --strict` escalates it), `lock-stale`.
  Under `$XML_OUTPUT_FILE` (or `--junit`), `rr validate` writes one JUnit
  case per check family, so `rr_model`'s `<name>_test` is per-case evidence.
- **`multi-parent-refines`** ({ref}`rules`), an error by default: a
  requirement refines at most one parent, so `refines` forms a tree and each
  test case's evidence rolls up one chain of requirements. Two parents would
  make one case the whole basis of two requirements' VERIFIED verdicts through
  derived rollups ({ref}`derived-verdicts`). `rr validate`, `<model>_test`,
  `rr report` (exit 2) and the editor's save guard (409) raise it;
  `config.rules: {multi-parent-refines: warning}` (or `off`) relaxes it.
- **`multi-parent-implements`** ({ref}`rules`), an error by default: a
  requirement that implements a mitigation has no other parent, neither a
  second mitigation nor a requirement it refines. A mitigation's VERIFIED is
  derived from the requirements that implement it, so either would make one
  case the whole basis of two VERIFIED verdicts that are not on one chain.
  Raised where `multi-parent-refines` is; `config.rules:
  {multi-parent-implements: warning}` (or `off`) relaxes it. One mitigation
  may still mitigate several risks, and one requirement may still satisfy
  several user needs.
- **Attribution** ({py:mod}`rules_requirements.attribution`): the owner map,
  quarantine codes `multi-tag`, `attribution-conflict` and
  `same-code-multiple-owners` (the same source file and case path, or a
  `variants` group, owned twice; or one case path owned twice where one
  target is a `suite:`/`record:` pseudo-target and a source file is not
  recorded), and `check_invariant()`. Retries
  (`test_attempts/`), repeated runs, shards and several evidence roots of one
  case merge into one result before attribution.
- **Verification sets** ({ref}`evidence`): an entity's verdict is computed
  over every case it owns or expects. Member states `missing`, `not-run`,
  `moved` and `quarantined` join the case results, and verdicts gain `basis`
  (`own` / `derived` / `own+derived`) and `derived_from`.
- **New statuses** <span class="rr-status">INVALID</span> (a quarantined case
  names the entity; rolls up like FAILED) and
  <span class="rr-status">INCOMPLETE</span> (a member missing, not run,
  skipped or moved; rolls up like PARTIAL), with the counts
  `requirements_invalid` and `requirements_incomplete`.
- **The verification-set lock** ({ref}`verification-lock`):
  `verification.rrlock` maps each case to one id and pins the sets; it adds
  expected members and never creates ownership.
  `rr sets lock [--write] [--allow-removals]`, `rr sets check`,
  `rr sets show ID`; {py:mod}`rules_requirements.lock`. An entry of a
  `suite:`/`record:` pseudo-target whose case now runs under another target
  (JUnit moved into a testlogs tree) is `lock-stale`, and
  `rr sets lock --allow-removals` drops it.
- **Report v2** ({doc}`guides/outputs`): schema
  `rules_requirements/report/v2` (`schema/report.v2.schema.json`); the inverse
  matrix `cases` (every case with one owner or `null`), `attribution` (mode,
  `main_repo`, `variants`, lock, lane, per-target counts, quarantines,
  issues, granularity), each
  entity's `set` and `members`; Markdown and HTML gain a quarantine banner,
  set columns and member tables, a "Case attribution" section and the
  INVALID/INCOMPLETE badges. New gaps: `invalid`, `multi-tag`,
  `attribution-conflict`, `same-code-multiple-owners`, `incomplete`,
  `missing-case`, `flaky`, `mixed-builds`, `unlocked-member`,
  `lock-owner-changed`, `lock-stale`, `unpinned-sets`, `unclaimed-tag`,
  `tag-mismatch`, `duplicate-case`, `coarse-claim`, `ambiguous-source`,
  `unattributed-failure`.
- **CLI.** `rr report --on-attribution-error {fail,warn}`, `--lane NAME`,
  `--lane-targets FILE`, `--sets-lock PATH`, `--no-lock`, and exit `3`;
  `rr attribution [--check] [--suggest] [--unowned]`; `rr sets`;
  `rr check-report REPORT.json` (it re-proves from the JSON alone that every
  case key is in its one spelling, that no case and no test code has two
  owners, that a case naming two ids owns nothing, and that each verdict its
  own set backs is consistent with it: {doc}`guides/outputs`, *Checking a published
  report*); `rr scan --strict`; `rr migrate apply --stage model
  [--compress]`; `rr validate --known-targets FILE --sets-lock PATH --junit
  PATH`; `rr graph --cases`; `rr serve --lane-targets NAME=FILE`
  ({doc}`reference/cli`).
- **Bazel** ({doc}`guides/bazel`): `rr_model(lock = ...)`,
  `rr_report(check, lane, lane_targets, on_attribution_error)` with
  `<name>_check_test` (`rr check-report`), and `rr_sets_lock_test` with
  `.update`.
- **Web editor and agents** ({doc}`guides/web-editor`): the save guard
  refuses with 409 any edit that would give a case two owners (or introduce
  a bad selector or target, a second `refines` parent, or a lock owner
  change), a live precheck, the
  verification-set widget, the case ledger (`#/cases`) with checked
  **Move…**, **Update lock…**, and the *Assign test cases* agent workflow,
  which only proposes owners into the attribution worksheet.
- **Ingest**: `TestCase.declared`, `scope` and `synthetic`; `[rr:ID]` name
  tags; nested `<testcase>`s; `rr.file`, `file` and `line`; a records file's
  document-level `target:` and scalar `requirement`.
- **Docs**: {doc}`one-test-case-one-requirement`; the second half of
  {doc}`guides/migrating-to-per-case`; the standards page's
  {ref}`standards-one-owner`. The thermostat example runs in model mode with
  a lock, a records target and one id per test case.

### Changed

These are the intended semantic breaks. Each says what a consumer must do.

**Model**

- **Two entities naming one target is now `shared-case`**, a hard error
  (`rr validate` and `<model>_test` fail, `rr report` exits 2, the editor
  refuses the save). *Do:* replace both whole-target references with the
  cases each entity owns. `rr migrate plan` on 0.2 lists every such pair, and
  the pin-bump change must carry the fix.
- **0.2 claim forms still parse**: a bare label, `{target}` or
  `{target, level}` is a whole-target claim with a `bare-target-reference`
  warning. *Do:* nothing now unless CI runs strict (see *Modes and Bazel*);
  convert them to `cases` (or `whole: true` with a `reason`) before 0.4,
  where the warning becomes an error.
- **A whole-target claim of a target without results is now expected.** A
  claim (bare or not) of a target that has no results in this evidence (the
  HIL target another lane runs, say) is a `not-run` member, so the entity
  reads INCOMPLETE (0.2 ignored the claim) and `--fail-on unverified` fails.
  *Do:* pass that lane's evidence too, report the lane with
  `--lane`/`--lane-targets`, or move the claim to the entity the lane
  reports.
- **A requirement that refines two or more parents is an error**
  (`multi-parent-refines`: `rr validate` and `<model>_test` fail, `rr report`
  exits 2, the editor refuses the save). 0.2 rolled one child's verdict up
  into every parent, so one test case could be the whole basis of several
  requirements' verdicts. *Do:* keep one parent and split the child into one
  requirement per parent, each with its own cases; or set
  `config.rules: {multi-parent-refines: warning}` while you restructure.
- **A requirement that implements a mitigation and has another parent is an
  error** (`multi-parent-implements`, raised where `multi-parent-refines`
  is): one requirement implementing two mitigations, or implementing one and
  refining a requirement, made each of its cases the basis of two VERIFIED
  verdicts. *Do:* merge the mitigations into one that `mitigates` every risk
  they covered; or let the parent requirement implement the mitigation (its
  children's cases then roll up one chain); or split the requirement; or set
  `config.rules: {multi-parent-implements: warning}` while you restructure.
- **A 0.3 model fails loudly on 0.2.** The new keys (`cases`, `whole`,
  `reason`, `validated_by`, `verified_by` on mitigations, the six `config`
  keys, the new rule names) are unknown fields or keys to 0.2. *Do:* bump
  every consumer that reads the model (CI, the editor, sibling repositories)
  together.

**Evidence**

- **A case naming two ids from any producer is quarantined**: it counts for
  no requirement, every id it names reads INVALID, and `rr report` exits 3.
  Re-ingesting archived 0.1/0.2 evidence shows its multi-counts as
  quarantines; there is deliberately no "legacy many-to-many" switch. *Do:*
  give each test one id (split tests that verify two things;
  `rr migrate apply --stage tags` rewrites Python tags). Only for a report
  whose quarantines are intentional, `--on-attribution-error=warn` keeps the
  exit status; it never changes a verdict.
- **Old JUnit still parses**: repeated or comma-separated `requirement`
  properties and the googletest `requirements` property are read as declared
  ids. *Do:* nothing.
- **Whitespace now separates ids.** A value such as `requirement="REQ-1
  REQ-2"` is two ids (0.2 read it as one id and reported `unknown-id`), so
  such a case is quarantined (`multi-tag`, exit 3), and the pytest and
  `@rr.verifies` hooks warn RR-E101 for `"REQ-1 REQ-2"` (an error under `-W
  error`). *Do:* write one id.
- **`[rr:ID]` name tags now declare ids.** 0.2 ignored them; 0.3 reads them
  like a `requirement` property: they own the case in hybrid mode and
  cross-check it in model mode, so verdicts can rise (or a case be
  quarantined) at the pin bump. *Do:* review the verdict diff of the bump
  (`rr migrate plan` on 0.3 counts the newly attributed cases).
- **Exit-status cases declare no id.** The case `rr_evidence` and `rr wrap`
  add for a failing exit status is `rr.scope=target`: it declares no id
  (0.2 copied the run's ids) and taints every case claimed on its target,
  which reads `error`; verdicts are unchanged. The `rr migrate` worksheet
  omits a group's `target_scope` when it is empty. *Do:* nothing, unless you
  read the raw cases.
- **One case path under a pseudo-target and another owner is quarantined.**
  JUnit outside `bazel-testlogs` is filed under `suite:<name>`, which cannot
  be pinned to a build target: when its case path is owned by another entity
  elsewhere and a source file (`rr.file`) is not recorded for each, every
  such case is quarantined `same-code-multiple-owners` (it may be a copy of
  one target's results counted twice). *Do:* pass JUnit under its target's
  `bazel-testlogs` path (or `rr wrap --target`), record `rr.file`, or give
  the cases one owner.
- **Retries are merged, not double-counted.** `test_attempts/attempt_N.xml`
  and the final `test.xml` are one result per case: the final attempt
  decides, and a pass after a failed attempt is flaky — UNDER-VERIFIED under
  the default `config.flaky: under-verify`. *Do:* pass the whole testlogs
  directory (not a `**/test.xml` glob) so retries are seen, and choose
  `config.flaky`.
- **Suite-level requirement properties are no longer inherited** by the
  suite's cases (`suite-level-requirement` warning). *Do:* declare the id on
  each case, or claim the cases in the model.
- **Bazel's synthetic results are recognised** (the generated `test.xml` of a
  target that writes no JUnit): its case path is `[target]`, and only a
  `whole` claim selects it. *Do:* claim such targets with `whole: true` and a
  `reason`.

**Python API**

- `TestCase.requirements` is a read/write alias of `declared`, with a
  `DeprecationWarning`. *Do:* read and write `declared`.
- `build_matrix(model, evidence, current_build, references)` keeps its
  signature and gains keyword-only `lock=None`; `Matrix.attribution` is new.
  *Do:* nothing.
- `Verdict` gains `members`, `basis` and `derived_from`; `Verdict.evidence`
  is kept as a view of the owned members. *Do:* read `members` for new code.
- `Evidence.for_id` is deprecated (it returns cases *declaring* an id, and
  no verdict uses it); `Evidence.target_status` is kept but unused. *Do:* use
  `matrix.attribution.members_of(entity_id)`.
- `JUnitWriter.cases` is a read-only tuple, and a recorded case's
  `requirements` a read-only alias: code that re-attributed a recorded case
  now raises `AttributeError`. *Do:* record a new case (or use `CheckPlan`).
- Constructor positions changed. `JUnitWriter` no longer takes `cases` (its
  fifth field in 0.2), so `JUnitWriter("s", "", "", {}, [])` now sets
  `file`; `VerifiedBy` is `(target, cases, whole, level, ...)` (0.2:
  `(target, level, extra)`), and `VerifiedBy("//p:hw", "hil")` raises
  `TypeError` instead of claiming the selectors `h`, `i` and `l`; `CaseRow`
  gained `line` before `flaky`. *Do:* pass every field after the first by
  keyword.

**Statuses, gaps and reports**

- INCOMPLETE and INVALID are new statuses. *Do:* handle them wherever you
  switch on a status: CI step summaries, dashboards, site generators.
- **A stale member under-verifies the whole set.** 0.2 let a fresh result
  win over a stale one; 0.3 judges the set, so one member stamped with
  another build than `--current-build` makes it UNDER-VERIFIED. *Do:* re-run
  the stale cases on the current build.
- **An entity whose only cases were skipped reads INCOMPLETE** (0.2:
  UNVERIFIED), and its user need reads PARTIAL instead of UNVALIDATED.
  *Do:* nothing, unless you gate on UNVERIFIED; make the cases runnable.
- **`--fail-on gaps` fails on more gaps.** Without `config.sets_lock`, any
  report where a set has tag-owned, glob or whole-target members carries one
  `unpinned-sets` gap (and a `--queue-out` item). And every 0.3 attribution
  issue is a gap, warnings included, so `--fail-on gaps` can exit 1 on a
  project 0.2 passed even with the sets locked and every verdict VERIFIED
  (the plain `pytest --junitxml=junit.xml` flow outside a testlogs tree
  raises `unscoped-evidence`, for one). The attribution issues that are gaps
  are `duplicate-case`, `unscoped-evidence`, `suite-level-requirement`,
  `coarse-claim`, `tag-mismatch`, `unclaimed-tag`, `misdirected-evidence`,
  `unknown-id`, `same-path-multiple-owners`, `ambiguous-source`,
  `level-mismatch`, `unlocked-member`, `lock-stale`, `lock-owner-changed`,
  `lock-invalid` and `multi-verifies-annotation` (under `--scan`);
  {ref}`gap-issues` gives each one's fix. *Do:* first move JUnit written
  outside a testlogs tree into one (`unscoped-evidence`, which no rule
  configures: write it to `testlogs/<pkg>/<name>/test.xml`), because that
  changes its case keys from `suite:<name>#...` to the build target's; then
  lock (`unpinned-sets` and the lock findings: set `config.sets_lock` and run
  `rr sets lock --write`, which works in hybrid mode; a lock written before
  the move keeps the old `suite:` entries, which read as `lock-stale`
  until `rr sets lock --write --allow-removals` drops them); resolve the
  rest (`multi-verifies-annotation`: one id per annotation; the others as
  the table says); or configure the rule
  (`config.rules: {<rule>: off}` drops the issue and its gap; `warning`
  keeps the gap); or stop gating on gaps.
- `unattributed-failure` replaces `untraced-failure`, which is still emitted
  alongside it in 0.3.x. *Do:* move readers to the new kind.
- The JSON report's `schema` is `rules_requirements/report/v2`. `evidence[]`
  is kept for 0.3.x and every 0.2 summary key is still written (new ones are
  added); `kind: "target"` evidence
  entries are gone (a whole-target claim lists the target's cases). A case is
  named by its key `<target>#<path>` in `unknown_evidence` and the
  `unknown-id` gap, and `summary.test_cases` counts case keys. *Do:* check the
  schema string, and read `cases` and each entity's `members`.
- **Exit codes**: the meaning of `0`, `1` and `2` is unchanged, but more
  findings reach them: `--strict` escalates the new 0.3 warnings (*Modes and
  Bazel*), `--fail-on failed` counts INVALID, and `--fail-on unverified`
  counts INCOMPLETE; `3` is new (a quarantine). *Do:* make CI distinguish
  `3` if it treated every non-zero status alike.

**Hooks**

- googletest records the property `requirement` (0.2: `requirements`);
  ingest reads both. Rust trace lines carry a single `requirement`; the list
  form is still read, and a list naming more than one id is quarantined.
  *Do:* nothing, unless you parse these files yourself.
- pytest writes only the nearest scope's id (0.2 accumulated the ids of every
  scope). *Do:* check that a function marker under a module `pytestmark`
  names the id you mean.
- pytest's RR-E102 guard fails a test that records a raw `requirement`
  property past the single-id API. *Do:* use `@pytest.mark.rr`.
- `CheckPlan` keeps a recorded check's tag after rig trouble (0.2 withdrew
  the passed checks' tags): the requirement reads INCOMPLETE through the
  skipped checks. *Do:* nothing, unless you relied on the withdrawal.

**Modes and Bazel**

- `config.attribution` defaults to `hybrid`: an existing tag-based project
  keeps its attribution, except for multi-id tags and shared targets (above).
  *Do:* nothing to start; move to `model` with the migration guide.
- `rr_report` fails the build on a quarantine (`on_attribution_error =
  "fail"`, the default), and builds `<name>_check_test` whenever it builds a
  JSON report (`check = False` opts out). The macros' other arguments are
  unchanged (`rr_model`'s new `lock` comes after `visibility`, so its 0.2
  positional order still holds). *Do:* fix the quarantine; use `"warn"`
  only for intentional fixtures.
- **Strict now fails on the new 0.3 warnings.** `rr validate --strict`,
  `rr report --strict`, `rr_model(strict = True)` and `rr_report(strict =
  True)` escalate every warning, and 0.3 adds warnings a 0.2 project raises
  at once: `bare-target-reference`, `unknown-id`, `coarse-claim`,
  `suite-level-requirement`, `unscoped-evidence`,
  `same-path-multiple-owners`, ... So a strict CI that passed on 0.2.1 fails
  on 0.3.0 (`rr validate`: exit 1; `rr report`: exit 2 for model warnings, 1
  for attribution warnings). *Do:* convert the 0.2 claims in the pin-bump
  change; or set `config.rules: {bare-target-reference: warning}` and accept
  that strict still escalates it (a warning rule cannot be exempted from
  strict); or drop strict until the migration's last step.

### Removed

No command, rule, report key or hook. Python constructors lost or moved
positional fields (`JUnitWriter(cases=...)`; see *Python API* above). 0.4.0
removes the `TestCase.requirements` alias, the report's `evidence[]` view
and the `untraced-failure` gap.

### Deprecated

- Multi-id authoring in every hook: pytest markers, `@rr.verifies`,
  `JUnitWriter` lists, `RR_VERIFIES` and `rr::verifies!` with several ids
  (warn now, quarantined in the report; a collection, import or compile
  error in 0.4).
- The 0.2 claim forms (`bare-target-reference`, an error by default in 0.4)
  and multi-id *verifies* source annotations (`multi-verifies-annotation`,
  likewise).
- `attribution: hybrid` (0.4 defaults to `model`, and hybrid warns
  `hybrid-mode`).
- `TestCase.requirements`, `Evidence.for_id`, the `untraced-failure` gap and
  the report's `evidence[]` view.

Still deferred: `rr migrate plan --agent` (agent proposals are made in the
web editor's *Assign test cases* workflow, into the worksheet).

### Upgrade guide

{doc}`guides/migrating-to-per-case`: on 0.2, plan, decide, apply the tags
and verify them; then pin 0.3 in hybrid mode, `rr migrate apply --stage
model`, and lock.

## 0.2.1 (2026-10-04)

A patch release for projects migrating to one requirement per test case
whose tests run under Bazel. Nothing else changes: verdicts, reports and the
report goldens are byte-identical to 0.2.0.

### New: `rr migrate verify`

- **`rr migrate verify --worksheet W.rrplan --evidence NEW [--baseline OLD]
  [--allow-missing] [--model DIR]`** ({ref}`migrate-verify`) checks the test
  evidence of a run after `rr migrate apply` against the worksheet, case by
  case key: every decided case must declare exactly its owner (no id for
  `none`); with `--baseline`, every other case must declare the ids it had
  before (in any order; a target-scope result's are not compared) and no
  case of the baseline may be missing. A case with no result is an error;
  `--allow-missing` (a HITL or manual target CI does not run) makes it a
  warning when its target has no result file at all in the new evidence,
  never when the target ran (a case renamed or lost by the rewrite). A
  target with any result file ran: a `test.xml` that holds no testcase
  (pytest collected nothing) or only Bazel's synthetic whole-run result
  counts. A decided
  case that declared no id before and declares none after counts only
  through `verified_by` (a model edit apply does not make): it is listed in
  a note, not an error; with a model (`--model`, or the worksheet's), the
  note says whether `verified_by` gives its target exactly its owner or the
  case is pending a model edit, and also lists decided cases whose target
  `verified_by` still gives to other requirements. Without a model only
  declared ids are checked. One line per offending case (expected and found
  ids) and exit `1`; exit `0` with a summary; exit `2` for an unreadable or
  invalid worksheet, evidence paths holding none, or evidence that names no
  build target while the worksheet's cases belong to build targets (JUnit
  files outside a `bazel-testlogs` / `testlogs` directory are keyed by
  suite name). It reads every evidence
  shape `rr` ingests (pytest, `rr_node_test`, `rr_case.h`, googletest, ...).
  It is the verification path where the collection check cannot run — Bazel
  `py_test` targets importing through their runfiles: apply with
  `--no-collect-check` (and `--trust-main-guard` only if needed), push, then
  verify against the CI evidence before merging.

### New: `rr migrate apply --trust-main-guard`

- **Opt-in, off by default.** By default `rr migrate apply` judges the code
  only an `if __name__ == "__main__":` block runs like any other code, as
  0.2.0 does. `--trust-main-guard` leaves out of the static guards the code
  that never runs when pytest imports a test module — the body of an
  `if __name__ == "__main__":` block (either operand order, either quote; not
  its `else`) and the bodies of module-level functions reachable only from
  it. A script-style test module whose `main()` loads a helper with
  `importlib.util.spec_from_file_location` refuses every rewritten file in
  the tree without it, because an import call the codemod cannot name may
  import any of them. The exclusion is **best-effort**: static analysis
  cannot prove what Python runs at import (a name computed at run time, a
  `builtins` alias, `__getattribute__`, `runpy.run_module(...,
  run_name="__main__")` in another file all get past it), so the project's
  fail-closed rule keeps it opt-in. Only use it together with a definitive
  check: the collection check, or `rr migrate verify` against fresh test
  evidence before merging. apply prints a warning saying so whenever the
  flag is given. With the flag, such a function is still judged when anything that may run at import
  time names it (a module-level call, an alias, a `getattr` / `globals()`
  string, a test, a default argument), when it is decorated, rebound or named
  like a test or a hook, or when another scanned file imports it, passes its
  module around, reads it from `sys.modules` or names it on a pytest item's
  `.module` / `.obj`. Nothing in the file is excluded when it may rebind
  `__name__`, when code that may run at import looks names up dynamically
  (`globals()`, `vars()`, `eval`, a computed `getattr`,
  `inspect.getmembers`, `__dict__`, `sys.modules`, a frame), or when the
  block launches the tests in-process (`pytest.main()`, `unittest.main()`:
  a `py_test` whose main is the file runs the block before collection); nor
  anywhere when another scanned file may reach any module's functions
  without importing it (a computed `sys.modules` read, a frame, `eval` /
  `exec`, a `pytest_pycollect_makeitem` hook, a computed lookup on a pytest
  item's module).

## 0.2.0 (2026-10-04)

Per-case runners and migration tooling, towards **one test case, one
requirement**: a test case verifies at most one requirement, and a set of test
cases may verify one requirement. This release is additive — no verdict,
report or model semantics change, and reports built from the same evidence are
byte-identical (the thermostat and integration report goldens are unchanged).

### New: per-case runners

- **`rr_node_test`** ({ref}`node-test`, {ref}`rr-node-test`): a node:test file
  (`test()`, `it()`, `describe()`) becomes one JUnit case per test instead of
  one result for the whole file. Pass your rules_js `js_test` as `rule`; the
  file runs as `js_test` runs it and the target exits with node's own exit
  code. Tests declare their one requirement with `verifies(t, "REQ-1")`
  (`@rules_requirements//js:verifies.cjs`, path in `$RR_NODE_VERIFIES`; it
  throws on a malformed id, RR-E104, or a second id, RR-E101) or with raw
  `rr.requirement=` / `rr.level=` / `rr.artifact.<key>=` diagnostics. Every
  case carries `rr.file`, the file that defines the test. Failures outside any
  test (a load error, a non-zero exit with no failed test, a failing root
  `after()`, a failing `describe` hook, a clean exit before node:test finished
  reporting) become `error` cases with `rr.scope=target`; two tests that report
  as one case key get a warning in the log. Needs Node 20 or newer for per-case
  results; on Node 18,
  or with `RR_NODE_TEST_PLAIN=1`, the file runs plainly and one result with
  `rr.synthetic=true` covers the target. rules_requirements does not depend on
  rules_js (it is a dev dependency for its own fixtures): a consumer adds
  `bazel_dep(name = "aspect_rules_js", version = "3.2.2")` (or newer), whose
  default Node toolchain is enough. CI runs the runner on Node 18, 20, 22 and
  24.
- **`rr_case.h`** and **`@rules_requirements//cc:case`** ({ref}`rr-case-h`):
  one JUnit case per test function for plain-assert C/C++ tests, without
  googletest. `RR_CASE(name[, "REQ-1"])` defines a case, `RR_CHECK(expr)` is an
  `assert()` kept under `NDEBUG`, and `rr::RunCases(argc, argv, suite[,
  {{"name", fn, "REQ-1"}, ...}])` runs them — the list form converts an
  existing `main()` without moving its functions. On POSIX each case runs in
  its own forked child, so a failing `assert()`, a crash or an uncaught
  exception fails that case only; the binary still exits 1 if any case failed.
  More than one id per case does not compile (RR-E101); a malformed id makes
  the case an error (RR-E104). JUnit goes to `$XML_OUTPUT_FILE` or
  `--rr_junit=PATH`; `--rr_list` and `--rr_case=NAME` list cases and run one
  in-process for a debugger; `--test_filter` and sharding are honoured. A run
  killed mid-case still reports the cases that finished and names the one that
  did not. `rr::RunCases` may be called more than once in one binary (new
  `RR_CASE` cases next to a converted list): the JUnit holds every call's
  suite. Under `bazel coverage` on Linux, `//cc:case` links libgcov's
  `__gcov_dump` and `__gcov_reset` so each child's counts are kept; a
  toolchain without a gcov runtime turns that off with
  `--@rules_requirements//cc:coverage_hooks=false`. LeakSanitizer leaks fail
  the case that leaked.
- **`rr scan`** recognises `RR_CASE(name, "REQ-1")`, written on one line, as a
  verifies annotation bound to the case.

### New: hooks for one requirement per test case

- **`CheckPlan`** ({ref}`checkplan`): a hardware run as ordered steps (actions,
  owned by no requirement) and checks (one JUnit case each, at most one
  requirement each). A device failure fails every check it kept from running,
  each through its own case; rig or setup trouble records one untagged
  `<suite>::rig` error and skips the checks that never ran; a planned check
  never executed is an error; an operator's `KeyboardInterrupt` or a clean
  `SystemExit` is never the device's; a harness bug records a `<suite>::harness`
  error and raises `HarnessError`. On rig trouble the 0.2 plan also withdraws
  the tag of each passed check whose requirement is the tag of a check that
  never ran, so a partial run reads neither VERIFIED nor FAILED (0.3 drops
  this; the verdict stays the same). Re-exported from
  `rules_requirements.hooks.junit_writer`.
- **`JUnitWriter`**: a singular `requirement=` (one id; a malformed one raises
  RR-E104); `not_reached(names, reason)` for planned cases a device failure kept
  from running; the harness's source file, written as the `rr.file` property
  (by default `sys.argv[0]`, relative to the workspace; `file=""` writes none);
  `write(path, append=True)`, which adds the cases to the file already there
  and replaces it atomically. On POSIX, concurrent appends are serialised by a
  lock on the file, or on a sidecar `.<name>.lock` where the file cannot be
  locked (a read-only file on NFS, a dangling symlink); on Windows they are
  not.
- **`rr case`**: append one test case to a JUnit file (`$XML_OUTPUT_FILE` by
  default) from a shell script, with one `--requirement` at most. It exits 0
  whatever the case's status and 2 when it cannot record the case. Appends are
  locked as for `JUnitWriter.write(append=True)`.
- **`rr wrap --format junit --junit-in PATH`** and
  **`rr_wrapped_test(format = "junit", junit_in = ...)`**: pass on the JUnit a
  runner writes to a fixed path, adding the same exit-status taint as for
  libtest; a missing or non-JUnit report becomes one error case.

### New: migration tooling

- **Case keys and `rr cases`**: a test case is identified by `<target>#<path>`
  (the label that ran it and `<classname>::<name>`, NFC, with `[rr:ID]` name
  tags stripped). Bazel's generated report for a target that wrote no JUnit is
  recognised and becomes the single `[target]` case. Attempts, runs, shards and
  evidence roots fold into one row per key (the final attempt decides; an
  earlier failure marks it flaky). `rr cases --evidence ... [--target T]
  [--json]` lists every key with status, declared ids, flags and source file,
  without a model.
- **`rr migrate plan`**: the attribution worksheet. It computes today's union
  semantics over a model and its evidence and lists every case that counts
  toward two or more entities, grouped by target and test module/class, plus
  every target named by two or more requirements. Owners record one decision
  per group (`owner: REQ-11`, `none` or `?`) with per-case overrides. Output is
  YAML (`.rrplan`), JSON (`--json`) and Markdown (`--md`); `--merge` carries
  earlier decisions over; `model_edits` lists the `verified_by` removals and
  splits the decisions imply. Schema: `schema/worksheet.schema.json`, also
  published with the docs.
- **`rr migrate apply WORKSHEET --stage tags`**: rewrites pytest markers
  (decorators, module and class `pytestmark`) and `@rr.verifies` so each
  decided test names exactly its owner, laid out as black would and in the
  file's own encoding and line endings. It fails closed: whatever it cannot
  resolve — an undecided multi-id test, a declaration it cannot read, a test
  bound or imported dynamically at import or class-creation time, a file
  another file imports from or subclasses — refuses the change with exit 1,
  and by default nothing is written (`--partial` writes the files not linked
  to a refusal). Code in test, fixture and `setUp`-style hook bodies runs
  after collection and is not refused. `--dry-run` prints a diff; `--only
  PATH` limits the rewrite; `--model` checks the decided owners exist.
- **The collection check** (on by default): whenever apply would write
  anything, `--partial` and `--dry-run` included, it copies the tree under
  `--root` to a temporary directory, writes the rewritten files there (never
  in place), and runs `python -m pytest --collect-only` in both trees from
  `--root`, so the project's ini and `testpaths` decide what is collected.
  Each decided case the write settles must end with exactly its owner, every
  other test must keep exactly the ids it had, and the set of collected tests
  must not change; otherwise apply refuses, writes nothing and names each
  offending test with its before, after and expected ids. A collection error
  in either tree refuses too and prints pytest's output. This catches what the
  static guards cannot see: tests installed by a factory, a metaclass,
  `__init_subclass__`, `setattr` or `exec`.
  - `--python PATH`: the interpreter whose pytest and project dependencies
    collect the tests (default: the one running `rr`); only
    `rules_requirements` itself is added to its `PYTHONPATH`.
  - `--pytest-args "..."`: extra arguments for both collections, one
    shell-quoted string (`-c pytest.ini`, `-p my_project.plugin`,
    `--ignore=scripts`); `--pytest-args=--ignore=x` and `--pytest-args
    "--ignore=x"` both work.
  - `--no-collect-check`: write on the static guards alone, with a warning;
    for projects pytest cannot collect at all.
  - Limits: the check proves only what collects in its own environment (the
    `--python` interpreter, its packages, the current environment variables
    and the plugins named in `--pytest-args`): a test built only when `HW=1`
    is set, or a plugin your runner loads with `-p` that `--pytest-args`
    leaves out, is not checked. Collectors skipped at collection time
    (`pytest.importorskip`) are listed in a warning.
  - Symlinks fail closed: one resolving inside the tree is followed in both
    collections; one to a config or data file outside it is copied with its
    content; one reaching a test outside it (a directory, a `.py` file) that
    pytest would recurse into refuses and names the path. Apply never writes
    through a symlink.
- A draft guide, {doc}`guides/migrating-to-per-case`, walks through the
  steps: collect evidence, plan, decide, rewrite the tags, edit the model.
- `rr migrate apply` resolves a case only to a module pytest collects
  (`python_files`), and only to the source its evidence names (`rr.file`, as
  the worksheet's case rows carry it) when it names one: a C++ or Rust case
  whose path merely reads like a Python module, or a case of a record, is "not
  a Python test" and left alone.
- Ingest records the enclosing `<testsuite>` name as `TestCase.suite` (a new
  field after `properties`, so positional construction keeps working) and marks
  Bazel's generated result `rr.synthetic=true`. A `<testcase>`'s `file`
  attribute (`rr_case.h`, googletest) is its source when no `rr.file`
  property names one.
- Our own writers mark their whole-target results the same way, so one target
  has one case key whichever wrote it: `rr_evidence`'s result for a test that
  wrote no JUnit and `rr wrap`'s for a run that left no case are
  `rr.synthetic=true` (`[target]`); the `exit-status` case of `rr_evidence` and
  `rr wrap` (both formats), and `rr wrap`'s error for a missing or non-JUnit
  report, are `rr.scope=target`, so `rr migrate plan` lists them under
  `target_scope` instead of asking an owner to decide them. Their ids, and so
  0.2 verdicts, are unchanged.

### New: other

- `rr --version` prints the installed version.

### Changed

- `JUnitWriter`: a bare id string is one id (`add("a", "REQ-12")`), where
  0.1.0 split a string given as the list into characters (`R`, `E`, `Q`...);
  an empty or blank string is still no requirement, as in 0.1.0.
- `rr wrap --format libtest` prints an RR-E101 warning on stderr for each case
  that records several ids (`rr::verifies!` with two ids, or two calls naming
  different ids), and googletest's `RR_VERIFIES` does the same when a test
  gains its second id. Every id is still recorded.
- unittest (`rr.unittest_main`): a test whose subtest failed also gets a
  failed case under its own key (unittest reports no outcome for it), so the
  key reads failed, not missing.
- `rr_evidence` runs each test in the action's process group, so a cancelled
  build or the action's own timeout reaches the test and everything it
  started. On its own timeout the test gets `SIGTERM`, then `SIGKILL` after a
  2 s grace; the test's output is read on a thread, so a process the test left
  behind holding the output pipe never blocks the action. No verdict changes.

### Fixed

- `rr_wrapped_test` with a `py_binary` (or any target building more than its
  executable) as `test` failed analysis under Bazel 7 ("expands to more than
  one file"); the wrapper now runs the target's executable, and, for a
  checked-in script, a genrule output or a filegroup of one file (which have
  none), that one file, as 0.1.0 did.
- Labels from `bazel-testlogs` paths: a target whose name starts with `run_`,
  `shard_` or `attempt_` (`//pkg:run_tests`) lost its name to its package
  (`//:pkg`), and a package with a directory named `testlogs`
  (`//x/testlogs:y_test`) lost everything above it. Only Bazel's own run
  directories (`shard_1_of_4`, `run_2_of_3`, `test_attempts`) are skipped now,
  and the leftmost testlogs root is used. Reports show the right label for
  such targets, which changes their text.
- The pytest runner (`rr_py_test`) passes `--rootdir` set to the runfiles
  tree, so an ini file above it (the execroot's `pyproject.toml` in a local,
  unsandboxed run) no longer puts `bazel-out/<cfg>/bin/...runfiles` into
  every classname.
- `rr migrate apply --dry-run` ends with "N file(s) would be rewritten", not
  "N file(s) rewritten".
- `rr wrap` rejected its own options when they came first, as documented
  (`rr wrap --junit-xml rust.xml -- ./test`, `rr wrap --help`: "unrecognized
  arguments"); only `python -m rules_requirements.hooks.wrap` and the Bazel
  macros worked. Everything after `wrap` now goes to the wrapper.

### Deprecated

Declaring several requirement ids for one test case. Every id is still
recorded, exactly as before, but the hooks warn with
`rules_requirements.hooks.ids.MultipleRequirementsWarning`, a
`DeprecationWarning` ({ref}`multi-id-deprecation`):

- a pytest `rr` / `requirements` marker naming several ids (or several markers
  at one scope naming different ids, a marker and `@rr.verifies` on one
  function or class naming different ids, or a `pytest.param` mark naming
  several);
- `@rr.verifies` with several ids, or stacked decorators naming different ids;
- a `JUnitWriter` list, tuple or other iterable naming several ids,
  positionally or as `requirements=`. Lists of zero or one id are accepted
  silently;
- googletest `RR_VERIFIES` and Rust `rr::verifies!` naming several ids for one
  test (in one call or several): an RR-E101 line on stderr, not a Python
  warning.

The pytest marker warning is raised as the first test a marker applies to sets
up, so `-W error::DeprecationWarning` errors that test rather than the whole
session. `@rr.verifies` warns when it decorates, at import, and a `JUnitWriter`
call made at import warns there: escalated, either is a collection error that
interrupts the session.

From 0.3 a case naming several ids counts for no requirement; 0.4 rejects such
declarations.

### Deferred to 0.3.0

- `rr migrate plan --agent` (agent-proposed owners): owners decide every case
  by hand in 0.2.0.
- Label normalization: treating `@@//p:n`, `@//p:n`, `//p` and canonical
  `~` / `+` module-repository names as one target when the model is matched
  to evidence, with a `bad-target` check for anything else.

### Compatibility

- Additive: existing models, evidence, hooks, macros and reports behave as in
  0.1.0, and the report goldens are byte-identical. Everything new is opt-in.
- `JUnitWriter` accepts both `requirement=` and the old positional list or
  `requirements=`.
- Multi-id declarations keep their union semantics and only warn; a project
  without `filterwarnings = error` sees no test change.
- 0.3.0 is the semantic release: a case whose evidence names several ids is
  quarantined (it counts for no requirement), two requirements naming one
  target becomes a model error, and the model gains per-case selectors. Run
  `rr migrate plan` and `rr migrate apply --stage tags` on 0.2.0 first; every
  step is valid under 0.2.0's rules.
