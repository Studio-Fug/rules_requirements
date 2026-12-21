# SPDX-License-Identifier: AGPL-3.0-or-later
import json
import sys

import pytest
from conftest import MODEL, junit, shared_model, write

import rules_requirements
from rules_requirements import cli


def run(capsys, *argv):
    rc = cli.main(list(argv))
    out, err = capsys.readouterr()
    return rc, out, err


def test_validate(capsys, model_path, tmp_path):
    rc, out, _ = run(capsys, "validate", model_path)
    assert rc == 0 and "2 user needs, 3 requirements, 1 risks, 1 mitigations, 1 test methods" in out
    bad = write(tmp_path, "bad.yaml", MODEL.replace("satisfies: [UN-2]", "satisfies: [UN-7]"))
    rc, _, err = run(capsys, "validate", bad)
    assert rc == 1 and "dangling-reference" in err
    rc, out, _ = run(capsys, "validate", bad, "--format", "json")
    assert rc == 1 and "dangling-reference" in {i["code"] for i in json.loads(out)}
    rc, _, err = run(capsys, "validate", str(tmp_path / "missing"))
    assert rc == 1 and "not found" in err
    warn = write(
        tmp_path,
        "w.yaml",
        "config: {rules: {need-unsatisfied: warning, unknown-field: warning}}\nuser_needs: [{id: UN-1, title: x, extra: 1}]\n",
    )
    rc, _, err = run(capsys, "validate", warn)
    assert rc == 0 and "warning" in err
    rc, _, _ = run(capsys, "validate", warn, "--strict")
    assert rc == 1


def test_scan(capsys, model_path, tmp_path):
    write(tmp_path, "src/a.py", "# @rr(REQ-1): heats\ndef heat(): pass\n")
    write(tmp_path, "src/b.py", "# @rr(REQ-42)\n")
    rc, out, err = run(
        capsys, "scan", "--model", model_path, "--root", str(tmp_path), "--list", "--json", str(tmp_path / "refs.json")
    )
    assert rc == 1 and "src/b.py:1: REQ-42" in err
    assert "src/a.py:1: implements REQ-1 [def heat] — heats" in out
    assert json.loads((tmp_path / "refs.json").read_text())[0]["ids"] == ["REQ-1"]
    rc, out, _ = run(
        capsys, "check-annotations", "--model", model_path, "--root", str(tmp_path), "--exclude", "src/b.py"
    )
    assert rc == 0 and "all references resolve" in out
    rc, _, _ = run(capsys, "scan", "--model", model_path, "--root", str(tmp_path), "--files", "src/a.py")
    assert rc == 0
    bad = write(tmp_path, "bad.yaml", "user_needs: [{id: UN-1}]\n")
    rc, _, _ = run(capsys, "scan", "--model", bad, "--root", str(tmp_path))
    assert rc == 2


def test_report_outputs_and_fail_on(capsys, model_path, tmp_path):
    logs = tmp_path / "bazel-testlogs"
    junit(
        logs,
        "p/t/test.xml",
        [("a", "passed", ["REQ-1"], ""), ("b", "failed", ["REQ-2"], ""), ("c", "passed", ["REQ-3"], "hil")],
    )
    out = tmp_path / "out"
    rc, _, err = run(
        capsys, "report", "--model", model_path, "--evidence", str(logs),
        "--html", str(out / "r.html"), "--json", str(out / "r.json"), "--out", str(out / "r.md"),
        "--queue-out", str(out / "q.json"), "--title", "T", "--current-build", "sha=1",
    )  # fmt: skip
    assert rc == 0
    assert (
        "verification: 2/3 requirements (1 failed" in err
        and "FAILED: REQ-2" in err
        and "cost-pyramid warn: REQ-3" in err
    )
    assert json.loads((out / "r.json").read_text())["title"] == "T"
    assert (out / "r.md").read_text().startswith("# T")
    assert "<!doctype html>" in (out / "r.html").read_text()
    queue = json.loads((out / "q.json").read_text())["queue"]
    assert {q["kind"] for q in queue} >= {"failed", "pyramid"}
    for policy, expected in (("failed", 1), ("unverified", 1), ("gaps", 1), ("none", 0)):
        rc, _, _ = run(capsys, "aggregate", "--requirements", model_path, "--junit", str(logs), "--fail-on", policy)
        assert rc == expected, policy
    rc, _, _ = run(capsys, "report", "--model", model_path, "--evidence", str(logs), "--pyramid-policy", "error")
    assert rc == 1
    rc, _, err = run(capsys, "report", "--model", model_path, "--evidence", str(logs), "--pyramid-policy", "off")
    assert "cost-pyramid" not in err
    rc, _, err = run(capsys, "report", "--model", model_path, "--out", str(out / "r.pdf"))
    assert rc == 2 and "cannot infer" in err
    with pytest.raises(SystemExit):
        run(capsys, "report", "--model", model_path, "--current-build", "novalue")


def test_report_unverified_and_invalid_model(capsys, model_path, tmp_path):
    rc, _, err = run(capsys, "report", "--model", model_path, "--evidence", "--fail-on", "unverified")
    assert rc == 1 and "UNVERIFIED: REQ-1, REQ-2, REQ-3" in err
    bad = write(tmp_path, "bad.yaml", "requirements: [{id: REQ-1, title: x, satisfies: [UN-1]}]\n")
    rc, _, err = run(capsys, "report", "--model", bad)
    assert rc == 2 and "invalid" in err


def test_report_scan_and_unknown_evidence(capsys, model_path, tmp_path):
    write(tmp_path, "src/c.py", "# @rr(REQ-1)\ndef heat(): pass\n")
    x = junit(tmp_path, "e.xml", [("g", "passed", ["REQ-77"], "")])
    rc, out, err = run(
        capsys, "report", "--model", model_path, "--evidence", x, "--scan", "--root", str(tmp_path), "--json", "-"
    )
    d = json.loads(out)
    assert d["requirements"][0]["implemented_in"][0]["path"] == "src/c.py"
    assert "undefined ids: REQ-77" in err


def test_graph_and_ingest(capsys, model_path, tmp_path):
    for fmt, needle in (("dot", "digraph"), ("mermaid", "flowchart LR"), ("json", '"nodes"'), ("svg", "<svg")):
        rc, out, _ = run(capsys, "graph", "--model", model_path, "--format", fmt, "--methods")
        assert rc == 0 and needle in out
    x = junit(tmp_path, "e.xml", [("g", "passed", ["REQ-1"], "")])
    rc, _, _ = run(
        capsys, "graph", "--model", model_path, "--format", "svg", "--evidence", x, "--out", str(tmp_path / "g.svg")
    )
    assert rc == 0 and "#2e9d57" in (tmp_path / "g.svg").read_text()
    rc, out, _ = run(capsys, "ingest", x)
    assert json.loads(out)["cases"][0]["requirements"] == ["REQ-1"]
    bad = write(tmp_path, "bad.yaml", "user_needs: [{id: UN-1}]\n")
    assert run(capsys, "graph", "--model", bad)[0] == 2


def test_paths_resolve_against_bazel_working_directory(capsys, model_path, tmp_path, monkeypatch):
    monkeypatch.setenv("BUILD_WORKING_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("BUILD_WORKSPACE_DIRECTORY", str(tmp_path))
    rc, out, _ = run(capsys, "validate", "model.yaml")
    assert rc == 0
    m = __import__("rules_requirements.model", fromlist=["read_model"]).read_model(
        str(tmp_path / "model.yaml"), root=str(tmp_path)
    )[0]
    assert m.requirements["REQ-1"].location.path == "model.yaml"


def test_path_prefers_working_directory_but_falls_back_to_cwd(tmp_path, monkeypatch):
    runfiles = tmp_path / "runfiles"
    (runfiles / "req").mkdir(parents=True)
    (runfiles / "req" / "m.yaml").write_text("x")
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(runfiles)
    monkeypatch.setenv("BUILD_WORKING_DIRECTORY", str(work))
    assert cli._path("req/m.yaml") == "req/m.yaml"  # only exists in runfiles
    assert cli._path("out/report.html") == str(work / "out/report.html")  # outputs go to the user
    (work / "req").mkdir()
    (work / "req" / "m.yaml").write_text("y")
    assert cli._path("req/m.yaml") == str(work / "req/m.yaml")
    assert cli._path("-") == "-"
    assert cli._path("/abs") == "/abs"


def test_wrap_subcommand(capsys, tmp_path):
    # The documented spelling: wrap's options come first, then the command.
    xml = tmp_path / "x.xml"
    rc = cli.main(["wrap", "--junit-xml", str(xml), "--suite", "s", "--", sys.executable, "-c", "pass"])
    assert rc == 0 and xml.exists()
    with pytest.raises(SystemExit) as exc:
        cli.main(["wrap", "--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("usage: rr wrap") and "--junit-in" in out
    with pytest.raises(SystemExit) as exc:  # no command to run
        cli.main(["wrap", "--junit-xml", str(xml)])
    assert exc.value.code != 0
    # The wrapped command's argv is its own: `--pytest-args -x` is not joined
    # into `--pytest-args=-x` as it is for `migrate apply`.
    script, seen = tmp_path / "argv.py", tmp_path / "argv.json"
    script.write_text("import json, sys\nopen(sys.argv[1], 'w').write(json.dumps(sys.argv[2:]))\n")
    rc = cli.main(["wrap", "--junit-xml", str(xml), sys.executable, str(script), str(seen), "--pytest-args", "-x"])
    assert rc == 0 and json.loads(seen.read_text()) == ["--pytest-args", "-x"]


def test_ingest_with_extra_ingestor_spec(capsys, tmp_path, monkeypatch):
    (tmp_path / "noop_ing.py").write_text(
        "from rules_requirements.ingest import Ingestor, TestCase\n"
        "class N(Ingestor):\n    name='noop'\n    suffixes=('.noop',)\n"
        "    def ingest(self, p):\n        return [TestCase(name='n', status='passed', declared=('REQ-1',))]\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    f = write(tmp_path, "r.noop", "x")
    from rules_requirements import ingest

    try:
        rc, out, _ = run(capsys, "ingest", f, "--ingestor", "noop_ing:N")
        assert rc == 0 and json.loads(out)["cases"][0]["name"] == "n"
        # A third-party ingestor still filling the deprecated `requirements`
        # fills `declared`: tags, which only attribution resolves (P14).
        assert json.loads(out)["cases"][0]["declared"] == ["REQ-1"]
    finally:
        ingest._REGISTRY.pop("noop", None)


def test_ingest_prints_declared_scope_synthetic_attempt_and_file(capsys, tmp_path):
    write(
        tmp_path,
        "bazel-testlogs/pkg/t/test_attempts/attempt_1.xml",
        '<testsuite name="s"><properties><property name="requirement" value="REQ-9"/></properties>'
        '<testcase classname="m" name="a" file="pkg/t_test.py" line="4">'
        '<properties><property name="requirement" value="REQ-1, REQ-2"/></properties></testcase>'
        '<testcase name="exit-status"><properties><property name="rr.scope" value="target"/></properties>'
        "<error/></testcase></testsuite>",
    )
    rc, out, err = run(capsys, "ingest", str(tmp_path / "bazel-testlogs"))
    a, exit_status = json.loads(out)["cases"]
    assert rc == 0
    assert a["declared"] == a["requirements"] == ["REQ-1", "REQ-2"]
    assert (a["scope"], a["synthetic"], a["attempt"], a["file"], a["line"]) == ("case", False, 1, "pkg/t_test.py", 4)
    assert exit_status["scope"] == "target" and exit_status["declared"] == []
    assert err.count("[suite-level-requirement]") == 1 and "REQ-9" in err


def test_fail_on_counts_failures_on_needs_and_mitigations(capsys, model_path, tmp_path):
    x = junit(tmp_path, "e.xml", [("usability", "failed", ["UN-1"], ""), ("heat", "passed", ["REQ-1"], "")])
    rc, _, err = run(capsys, "report", "--model", model_path, "--evidence", x, "--fail-on", "failed")
    assert rc == 1 and "FAILED: UN-1" in err


def test_current_build_warns_when_no_identity_matches(capsys, model_path, tmp_path):
    x = junit(tmp_path, "e.xml", [("heat", "passed", ["REQ-1"], "", [("artifact.sha", "abc")])])
    _, _, err = run(capsys, "report", "--model", model_path, "--evidence", x, "--current-build", "git_sha=abc")
    assert "match no artifact identity" in err and "(sha)" in err
    _, _, err = run(capsys, "report", "--model", model_path, "--evidence", x, "--current-build", "sha=abc")
    assert "match no artifact identity" not in err


def test_case_appends_one_case(capsys, tmp_path, monkeypatch):
    from rules_requirements import ingest

    out = tmp_path / "results.xml"
    monkeypatch.setenv("XML_OUTPUT_FILE", str(out))
    monkeypatch.setenv("TEST_TARGET", "//bench:flash_test")
    monkeypatch.chdir(tmp_path)
    rc, _, _ = run(capsys, "case", "--name", "flash ok", "--requirement", "REQ-21", "--level", "hitl")
    assert rc == 0
    rc, _, _ = run(
        capsys,
        "case",
        "--name",
        "boot banner",
        "--status",
        "failed",
        "--message",
        "no banner in 30 s",
        "--classname",
        "bench.boot",
        "--artifact",
        "fw=1.2",
        "--file",
        "scripts/bench.sh",
        "--duration",
        "2.5",
    )
    assert rc == 0
    cases = ingest.collect([str(out)]).cases
    assert [(c.classname, c.name, c.status) for c in cases] == [
        ("flash_test", "flash ok", "passed"),
        ("bench.boot", "boot banner", "failed"),
    ]
    flash, boot = cases
    assert flash.declared == ("REQ-21",) and flash.level == "hitl" and "rr.file" not in flash.properties
    assert boot.declared == () and boot.artifact == {"fw": "1.2"} and boot.message == "no banner in 30 s"
    assert boot.properties["rr.file"] == "scripts/bench.sh" and boot.duration == 2.5


def test_case_appends_to_a_read_only_file(capsys, tmp_path):
    import stat

    from rules_requirements import ingest

    out = tmp_path / "d" / "ro.xml"
    out.parent.mkdir()
    rc, _, err = run(capsys, "case", "--out", str(out), "--name", "first")
    assert rc == 0, err
    out.chmod(0o444)  # the directory stays writable: that is all an append needs
    rc, _, err = run(capsys, "case", "--out", str(out), "--name", "second")
    assert rc == 0, err
    assert [c.name for c in ingest.collect([str(out)]).cases] == ["first", "second"]
    assert stat.S_IMODE(out.stat().st_mode) == 0o444


def test_case_rejects_more_than_one_id(capsys, tmp_path):
    out = str(tmp_path / "r.xml")
    rc, _, err = run(capsys, "case", "--out", out, "--name", "x", "--requirement", "REQ-1", "--requirement", "REQ-2")
    assert rc == 2 and "RR-E101" in err
    rc, _, err = run(capsys, "case", "--out", out, "--name", "x", "--requirement", "REQ-1,REQ-2")
    assert rc == 2 and "RR-E104" in err
    assert not (tmp_path / "r.xml").exists()
    rc, _, err = run(capsys, "case", "--out", out, "--name", "x", "--suite", "s")
    assert rc == 0 and '<testsuite name="s"' in (tmp_path / "r.xml").read_text()


def test_case_needs_an_output(capsys, monkeypatch):
    monkeypatch.delenv("XML_OUTPUT_FILE", raising=False)
    rc, _, err = run(capsys, "case", "--name", "x")
    assert rc == 2 and "XML_OUTPUT_FILE" in err


def test_case_bad_artifact_exits_2(capsys, tmp_path):
    out = str(tmp_path / "r.xml")
    rc, _, err = run(capsys, "case", "--out", out, "--name", "x", "--artifact", "nokv")
    assert rc == 2 and "KEY=VALUE" in err
    assert not (tmp_path / "r.xml").exists()


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out == f"rr {rules_requirements.__version__}\n"


def test_cases_lists_keys(capsys, tmp_path):
    write(
        tmp_path,
        "bazel-testlogs/pkg/t/test.xml",
        '<testsuite name="s"><testcase classname="m" name="a [rr:REQ-9]">'
        '<properties><property name="requirement" value="REQ-1"/></properties></testcase></testsuite>',
    )
    loose = junit(tmp_path, "loose/report.xml", [("b", "failed", [], "")])
    rc, out, err = run(capsys, "cases", "--evidence", str(tmp_path / "bazel-testlogs"), loose)
    assert rc == 0
    # The [rr:REQ-9] name tag is a declared id too (v0.3): two ids, a multi-tag case.
    assert out.splitlines() == ["//pkg:t#m::a\tpassed\tREQ-1,REQ-9\t-\t-", "suite:s#suite::b\tfailed\t-\t-\t-"]
    assert "2 case(s) in 2 target(s)" in err and "[unscoped-evidence]" in err and "suite:s" in err
    rc, out, _ = run(capsys, "cases", "--evidence", str(tmp_path), "--target", "//pkg:t", "--json")
    (row,) = json.loads(out)
    assert row["case"] == "//pkg:t#m::a" and row["declared"] == ["REQ-1", "REQ-9"]


def test_migrate_plan_and_apply(capsys, tmp_path, monkeypatch):
    from test_migrate import fixture_repo

    root = fixture_repo(tmp_path, monkeypatch)
    rc, _, err = run(
        capsys,
        "migrate",
        "plan",
        "--model",
        "requirements",
        "--evidence",
        "evidence",
        "--out",
        "plan.rrplan",
        "--json",
        "plan.json",
        "--md",
        "plan.md",
    )
    assert rc == 0 and "16 of 18 attributed evidence unit(s)" in err and "16 open" in err
    assert json.loads((root / "plan.json").read_text())["summary"]["contested_units"] == 16
    assert (root / "plan.md").read_text().startswith("# Attribution worksheet")
    rc, out, _ = run(capsys, "migrate", "plan", "--model", "requirements", "--evidence", "evidence")
    assert rc == 0 and out.startswith("# Attribution worksheet") and "schema: rules_requirements/" in out
    rc, _, err = run(
        capsys, "migrate", "plan", "--model", "requirements", "--evidence", "evidence", "--merge", "decided.rrplan"
    )
    assert rc == 0 and "16 decided, 0 open" in err

    # An undecided worksheet refuses every multi-id file and writes nothing.
    rc, _, err = run(capsys, "migrate", "apply", "plan.rrplan", "--stage", "tags")
    assert rc == 1 and "0 file(s) rewritten, 5 refused" in err and "owner is undecided" in err

    before = (root / "app/tests/test_config.py").read_text()
    rc, out, err = run(capsys, "migrate", "apply", "decided.rrplan", "--stage", "tags", "--dry-run")
    assert rc == 1 and "would hold back app/tests/test_config.py" in err
    assert out.startswith("--- a/app/tests/") and '+@pytest.mark.requirements("REQ-2")' in out
    assert (root / "app/tests/test_config.py").read_text() == before
    rc, out, err = run(capsys, "migrate", "apply", "decided.rrplan", "--stage", "tags", "--dry-run", "--partial")
    assert rc == 1 and "would rewrite app/tests/test_config.py" in err
    assert "4 file(s) would be rewritten, 1 refused" in err and "file(s) rewritten" not in err  # nothing was

    # All or nothing by default: test_modes.py is refused, so nothing is written.
    rc, _, err = run(capsys, "migrate", "apply", "decided.rrplan", "--stage", "tags", "--model", "requirements")
    assert rc == 1 and "0 file(s) rewritten, 1 refused" in err and "pass --partial" in err
    assert (root / "app/tests/test_config.py").read_text() == before
    rc, _, err = run(
        capsys, "migrate", "apply", "decided.rrplan", "--stage", "tags", "--model", "requirements", "--partial"
    )
    assert rc == 1 and "4 file(s) rewritten, 1 refused" in err
    assert "refused app/tests/test_modes.py" in err
    assert "//cc:codec_test#Codec::RoundTrip: no Python source of this module" in err
    assert "REQ-5: remove //web:clock_test" in err and "REQ-6: split //app/tests:smoke_test" in err
    assert (root / "app/tests/test_config.py").read_text() != before

    rc, _, err = run(
        capsys, "migrate", "apply", "decided.rrplan", "--stage", "tags", "--only", "app/tests/test_smoke.py"
    )
    assert rc == 0 and "0 file(s) rewritten, 0 refused" in err
    # Cases outside --only are counted, not listed as "another language".
    assert "decided case(s) outside --only were skipped" in err and "no Python source" not in err


def test_migrate_apply_refuses_inherited_tests(capsys, tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "test_inh.py").write_text(
        "import pytest\n\n\n"
        '@pytest.mark.rr("REQ-1", "REQ-2")\n'
        "class TestBase:\n    def test_x(self):\n        pass\n\n\n"
        "class TestSub(TestBase):\n    def test_y(self):\n        pass\n",
        encoding="utf-8",
    )
    sheet = write(
        tmp_path,
        "w.rrplan",
        """
        schema: rules_requirements/attribution-worksheet/v1
        groups:
        - target: //pkg:t
          group: pkg.test_inh.TestBase
          counts_toward: [REQ-1, REQ-2]
          owner: REQ-1
          cases: [{path: pkg.test_inh.TestBase::test_x}]
        - target: //pkg:t
          group: pkg.test_inh.TestSub
          counts_toward: [REQ-1, REQ-2]
          owner: REQ-2
          cases: [{path: pkg.test_inh.TestSub::test_x}, {path: pkg.test_inh.TestSub::test_y}]
        """,
    )
    before = (tmp_path / "pkg" / "test_inh.py").read_text(encoding="utf-8")
    rc, _, err = run(capsys, "migrate", "apply", sheet, "--stage", "tags", "--root", str(tmp_path))
    assert rc == 1 and "refused pkg/test_inh.py" in err and "inherits" in err
    assert "not defined where the codemod looked" in err and "TestSub::test_x" in err
    assert "declare no id" not in err
    assert (tmp_path / "pkg" / "test_inh.py").read_text(encoding="utf-8") == before
    # An owner the case does not count toward is rejected even without a model.
    with open(sheet, encoding="utf-8") as fh:
        typo = write(tmp_path, "typo.rrplan", fh.read().replace("owner: REQ-2", "owner: REQ-9"))
    rc, _, err = run(capsys, "migrate", "apply", typo, "--stage", "tags", "--root", str(tmp_path), "--dry-run")
    assert rc == 2 and "REQ-9 is not among the ids" in err


def test_migrate_plan_and_cases_without_evidence(capsys, model_path, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    rc, out, err = run(capsys, "migrate", "plan", "--model", model_path, "--evidence", str(empty))
    assert rc == 2 and out == "" and "no evidence found" in err and "[no-evidence]" in err
    rc, _, err = run(capsys, "cases", "--evidence", str(tmp_path / "nonexistent"))
    assert rc == 2 and "no evidence found" in err
    # One good path and one mistyped one: a warning naming the bad path.
    good = junit(tmp_path, "logs/report.xml", [("a", "passed", ["REQ-1"], "")])
    rc, _, err = run(capsys, "cases", "--evidence", good, str(tmp_path / "typo"))
    assert rc == 0 and f"[no-evidence] {tmp_path / 'typo'}" in err and str(good) not in err.split("[no-evidence]")[1]


def test_migrate_plan_rejects_a_malformed_merge(capsys, model_path, tmp_path):
    good = junit(tmp_path, "logs/report.xml", [("a", "passed", ["REQ-1"], "")])
    for i, groups in enumerate(('["just a string"]', "{a: 1}")):
        bad = write(
            tmp_path, f"m{i}.rrplan", f"schema: rules_requirements/attribution-worksheet/v1\ngroups: {groups}\n"
        )
        rc, _, err = run(capsys, "migrate", "plan", "--model", model_path, "--evidence", good, "--merge", bad)
        assert rc == 2 and "Traceback" not in err and ("expected a mapping" in err or "expected a list" in err)


def test_cases_tsv_escapes_control_characters(capsys, tmp_path):
    logs = tmp_path / "bazel-testlogs" / "pkg" / "t"
    logs.mkdir(parents=True)
    (logs / "test.xml").write_text(
        '<testsuite name="s"><testcase classname="m" name="line&#10;two&#9;tab"/>'
        '<testcase classname="  " name=" "/></testsuite>',
        encoding="utf-8",
    )
    rc, out, _ = run(capsys, "cases", "--evidence", str(tmp_path / "bazel-testlogs"))
    lines = out.splitlines()
    assert rc == 0 and len(lines) == 2 and all(len(line.split("\t")) == 5 for line in lines)
    assert "//pkg:t#m::line\\ntwo\\ttab" in out and "//pkg:t#[unnamed]" in out
    rc, out, _ = run(capsys, "cases", "--evidence", str(tmp_path / "bazel-testlogs"), "--json")
    assert {r["path"] for r in json.loads(out)} == {"m::line\ntwo\ttab", "[unnamed]"}


def test_migrate_apply_rejects_bad_worksheets(capsys, model_path, tmp_path):
    rc, _, err = run(capsys, "migrate", "apply", str(tmp_path / "none.rrplan"), "--stage", "tags")
    assert rc == 2 and "cannot read worksheet" in err
    bad = write(
        tmp_path,
        "bad.rrplan",
        "schema: rules_requirements/attribution-worksheet/v1\n"
        "groups:\n- {target: '//a:b', group: m, owner: REQ-7, cases: [{path: 'm::t', owner: 'REQ-1, REQ-2'}]}\n",
    )
    rc, _, err = run(capsys, "migrate", "apply", bad, "--stage", "tags", "--model", model_path, "--root", str(tmp_path))
    assert rc == 2 and "REQ-7 is not a requirement" in err and "more than one id" in err
    rc, _, err = run(capsys, "migrate", "plan", "--model", model_path, "--merge", str(tmp_path / "none.rrplan"))
    assert rc == 2 and "cannot read worksheet" in err
    invalid = write(tmp_path, "bad.yaml", MODEL.replace("satisfies: [UN-2]", "satisfies: [UN-7]"))
    rc, _, err = run(capsys, "migrate", "plan", "--model", invalid)
    assert rc == 2 and "model is invalid" in err
    rc, _, err = run(capsys, "migrate", "apply", bad, "--stage", "tags", "--model", invalid)
    assert rc == 2


def test_migrate_apply_ignores_unrelated_python_modules(capsys, tmp_path):
    """//fw:codec_test#codec::round_trip (C++) must not resolve to tools/codec.py
    and hold the whole apply back."""
    (tmp_path / "app" / "tests").mkdir(parents=True)
    (tmp_path / "tools").mkdir()
    (tmp_path / "app" / "tests" / "test_config.py").write_text(
        'import pytest\n\n\n@pytest.mark.rr("REQ-1", "REQ-2")\ndef test_load():\n    pass\n', encoding="utf-8"
    )
    (tmp_path / "tools" / "codec.py").write_text("def encode():\n    pass\n", encoding="utf-8")
    sheet = write(
        tmp_path,
        "plan.rrplan",
        """
        schema: rules_requirements/attribution-worksheet/v1
        groups:
        - target: //app/tests:t
          group: app.tests.test_config
          counts_toward: [REQ-1, REQ-2]
          owner: REQ-1
          cases: [{path: app.tests.test_config::test_load}]
        - target: //fw:codec_test
          group: codec
          counts_toward: [REQ-1, REQ-2]
          owner: REQ-2
          cases: [{path: codec::round_trip, file: fw/codec_test.cc}]
        """,
    )
    rc, out, err = run(
        capsys, "migrate", "apply", sheet, "--stage", "tags", "--dry-run", "--no-collect-check", "--root", str(tmp_path)
    )
    assert rc == 0, err
    assert "tools/codec.py" not in out + err
    assert "not a Python test (its evidence names fw/codec_test.cc)" in out + err
    assert "would rewrite app/tests/test_config.py" in out + err


def test_report_gates_on_invalid_and_incomplete(capsys, model_path, tmp_path):
    """0.3: a quarantined case makes the ids it names INVALID, which --fail-on
    failed counts; an INCOMPLETE set counts as unverified."""
    logs = tmp_path / "bazel-testlogs"
    junit(logs, "p/t/test.xml", [("both", "passed", ["REQ-1", "REQ-2"], ""), ("skip", "skipped", ["REQ-3"], "")])
    rc, _, err = run(capsys, "report", "--model", model_path, "--evidence", str(logs), "--fail-on", "failed")
    assert rc == 3 and "INVALID: REQ-1, REQ-2" in err  # a quarantine exits 3 (it wins over --fail-on's 1)
    assert "ATTRIBUTION ERROR: multi-tag: //p:t#suite::both declares REQ-1, REQ-2;" in err
    assert "(0 failed, 0 unverified, 0 under-verified, 2 invalid, 1 incomplete)" in err
    rc, _, err = run(capsys, "report", "--model", model_path, "--evidence", str(logs), "--fail-on", "failed",
                     "--on-attribution-error", "warn")  # fmt: skip
    assert rc == 1 and "ATTRIBUTION ERROR: multi-tag" in err  # warn changes the exit status, never a verdict
    junit(logs, "p/t/test.xml", [("one", "passed", ["REQ-1"], ""), ("skip", "skipped", ["REQ-3"], "")])
    rc, _, err = run(capsys, "report", "--model", model_path, "--evidence", str(logs), "--fail-on", "failed")
    assert rc == 0 and "ATTRIBUTION ERROR" not in err
    rc, _, err = run(capsys, "report", "--model", model_path, "--evidence", str(logs), "--fail-on", "unverified")
    assert rc == 1 and "INCOMPLETE: REQ-3" in err


def test_report_surfaces_every_attribution_issue_and_gates_on_errors(capsys, tmp_path):
    """same-path-multiple-owners, unscoped-evidence, level-mismatch and an
    ingest issue (suite-level-requirement) are gaps, never silent; one at
    error severity (rules: or --strict) makes rr report exit 1."""
    model_text = (
        "user_needs: [{id: UN-1, title: n}]\n"
        "requirements:\n"
        "  - {id: REQ-1, title: a, satisfies: [UN-1], verified_by: [{target: //a:t, cases: ['*'], level: hil}]}\n"
        "  - {id: REQ-2, title: b, satisfies: [UN-1], verified_by: [{target: //b:t, cases: ['*']}]}\n"
    )
    plain = write(tmp_path, "plain/model.yaml", model_text)
    gated = write(tmp_path, "gated/model.yaml", "config: {rules: {same-path-multiple-owners: error}}\n" + model_text)
    logs = tmp_path / "bazel-testlogs"
    junit(logs, "a/t/test.xml", [("run", "passed", [], "simulation")])
    junit(logs, "b/t/test.xml", [("run", "passed", [], "")])
    other = tmp_path / "hitl-artifacts"
    write(
        other,
        "copy.xml",
        '<testsuite name="copied"><properties><property name="requirement" value="REQ-2"/></properties>'
        '<testcase classname="suite" name="run"/></testsuite>',
    )
    evidence = ["--evidence", str(logs), str(other)]
    out = tmp_path / "out.json"
    rc, _, err = run(capsys, "report", "--model", plain, *evidence, "--json", str(out))
    gaps = {g["kind"]: g for g in json.loads(out.read_text())["gaps"]}
    assert {"same-path-multiple-owners", "unscoped-evidence", "level-mismatch", "suite-level-requirement"} <= set(gaps)
    assert gaps["same-path-multiple-owners"]["entity"] == "REQ-1"
    suite_level = gaps["suite-level-requirement"]
    assert suite_level["entity"] == "suite:copied" and suite_level["message"].startswith("suite copied (or a parent")
    assert str(tmp_path) not in out.read_text()  # no machine-specific evidence path in the report
    assert rc == 0 and "ATTRIBUTION ERROR" not in err
    assert "attribution: 4 warning(s) (level-mismatch x1, same-path-multiple-owners x1," in err
    rc, _, err = run(capsys, "report", "--model", gated, *evidence)
    assert rc == 1 and "ATTRIBUTION ERROR: [same-path-multiple-owners] case path 'suite::run' is owned by" in err
    rc, _, err = run(capsys, "report", "--model", plain, *evidence, "--strict")
    assert rc == 1 and "ATTRIBUTION ERROR: [unscoped-evidence] suite:copied:" in err


def test_graph_cases_gives_each_owned_case_one_in_edge(capsys, model_path, tmp_path):
    x = junit(
        tmp_path,
        "e.xml",
        [("g", "passed", ["REQ-1"], ""), ("h", "failed", ["REQ-2"], ""), ("both", "passed", ["REQ-1", "REQ-2"], "")],
    )
    rc, out, _ = run(capsys, "graph", "--model", model_path, "--format", "json", "--evidence", x, "--cases")
    assert rc == 0
    data = json.loads(out)
    cases = [n for n in data["nodes"] if n["kind"] == "case"]
    assert sorted(n["title"].split("::")[-1] for n in cases) == ["g", "h"]  # a multi-tag case is no one's: no node
    for n in cases:
        assert [e["source"] for e in data["edges"] if e["target"] == n["id"]] in (["REQ-1"], ["REQ-2"])
    rc, out, _ = run(capsys, "graph", "--model", model_path, "--format", "mermaid", "--evidence", x, "--cases")
    assert rc == 0 and "-->|verifies| case_" in out
    for fmt in ("dot", "svg"):
        rc, out, _ = run(capsys, "graph", "--model", model_path, "--format", fmt, "--evidence", x, "--cases")
        assert rc == 0 and ("rr-case" in out if fmt == "svg" else "verifies" in out)
    rc, _, err = run(capsys, "graph", "--model", model_path, "--cases")
    assert rc == 2 and "--cases needs --evidence" in err


def test_serve_reads_lane_target_files(tmp_path):
    from rules_requirements.cli import _serve_lanes

    write(tmp_path, "lanes/hitl.txt", "# the rig lane\n//pi/hitl:e2e_test\n\n@//pi/hitl:smoke_test\n")
    assert _serve_lanes(["hitl=lanes/hitl.txt"], str(tmp_path)) == {
        "hitl": ["//pi/hitl:e2e_test", "@//pi/hitl:smoke_test"]
    }
    assert _serve_lanes(None, str(tmp_path)) == {}
    with pytest.raises(SystemExit, match="cannot read"):
        _serve_lanes(["sw=lanes/none.txt"], str(tmp_path))


def test_scan_and_report_raise_multi_verifies_annotation(capsys, model_path, tmp_path):
    """`rr scan`, `rr check-annotations` and `rr report --scan` raise
    multi-verifies-annotation: an error by default since 0.4 (a warning when
    configured so, which --strict escalates again)."""
    write(tmp_path, "tests/test_a.py", "# @rr.verifies(REQ-1, REQ-2)\ndef test_foo(): ...\n")
    write(tmp_path, "tests/a_test.cc", "// @rr(REQ-1, REQ-2)\nTEST(A, B) {}\n")
    warn = write(tmp_path, "warn/model.yaml", shared_model(rules={"multi-verifies-annotation": "warning"}))
    for cmd in ("scan", "check-annotations"):
        rc, _, err = run(capsys, cmd, "--model", model_path, "--root", str(tmp_path))
        assert rc == 1 and err.count("error: [multi-verifies-annotation]") == 2, err
        assert "tests/test_a.py:1: def test_foo verifies REQ-1, REQ-2" in err
        rc, _, err = run(capsys, cmd, "--model", warn, "--root", str(tmp_path))
        assert rc == 0 and err.count("warning: [multi-verifies-annotation]") == 2, err
        rc, _, err = run(capsys, cmd, "--model", warn, "--root", str(tmp_path), "--strict")
        assert rc == 1 and "error: [multi-verifies-annotation]" in err
    off = write(tmp_path, "off/model.yaml", shared_model(rules={"multi-verifies-annotation": "off"}))
    rc, _, err = run(capsys, "scan", "--model", off, "--root", str(tmp_path))
    assert rc == 0 and "multi-verifies-annotation" not in err
    out = tmp_path / "r.json"
    args = ("report", "--evidence", "--scan", "--root", str(tmp_path), "--json", str(out))
    rc, _, err = run(capsys, *args, "--model", warn)
    assert rc == 0 and "multi-verifies-annotation x2" in err, err
    issues = [
        i for i in json.loads(out.read_text())["attribution"]["issues"] if i["code"] == "multi-verifies-annotation"
    ]
    assert len(issues) == 2 and issues[0]["severity"] == "warning"
    rc, _, err = run(capsys, *args, "--model", warn, "--strict")
    assert rc == 1 and "ATTRIBUTION ERROR: [multi-verifies-annotation]" in err
    rc, _, err = run(capsys, *args, "--model", model_path)
    assert rc == 1 and "ATTRIBUTION ERROR: [multi-verifies-annotation]" in err, err
