# SPDX-License-Identifier: AGPL-3.0-or-later
"""rr_gtest.h's RR_VERIFIES, compiled against a stand-in for googletest's API
(data/fake_gtest): one id is recorded as the singular ``requirement``
property; anything else fails the test (ADD_FAILURE) and records nothing."""

import os
import shutil
import subprocess
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
_INCLUDE = os.path.join(_REPO, "cc")
_FAKE = os.path.join(_HERE, "data", "fake_gtest")

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX compiler invocation")

_PROGRAM = r"""
#include "rr_gtest.h"

int main() {
  testing::TestInfo again{"Interlock", "SameIdTwice"}, calls{"Interlock", "TwoCalls"},
      listed{"Interlock", "Listed"}, spaced{"Interlock", "Spaced"}, padded{"Interlock", "Padded"},
      empty{"Interlock", "Empty"}, next{"Interlock", "NextTest"};
  testing::UnitTest* unit = testing::UnitTest::GetInstance();
  RR_VERIFIES("REQ-0");  // no running test (main, an Environment, SetUpTestSuite)
  unit->info = &again;
  RR_VERIFIES("REQ-1");
  RR_VERIFIES("REQ-1");
  unit->info = &calls;
  RR_VERIFIES("REQ-2");
  RR_VERIFIES("REQ-3");
  unit->info = &listed;
  RR_VERIFIES("REQ-4,REQ-5");
  unit->info = &spaced;  // a whitespace-separated string names two ids, as for the Python hooks
  RR_VERIFIES("REQ-7 REQ-8");
  unit->info = &padded;  // padding around ONE id is not a second id
  RR_VERIFIES(" REQ-9\t");
  unit->info = &empty;
  RR_VERIFIES("");
  RR_VERIFIES(nullptr);
  unit->info = &next;  // a new test starts with no id
  RR_VERIFIES("REQ-3");
  next.results = testing::TestResult{};  // --gtest_repeat: the same test, its result cleared
  RR_VERIFIES("REQ-3");
  return 0;
}
"""


def test_one_id_is_recorded_and_anything_else_fails_the_test(tmp_path):
    cxx = os.environ.get("CXX") or shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
    if not cxx or not os.path.exists(os.path.join(_INCLUDE, "rr_gtest.h")):
        pytest.skip("no C++ compiler (or cc/rr_gtest.h) available")
    src = tmp_path / "t.cc"
    src.write_text(_PROGRAM, encoding="utf-8")
    flags = ["-std=c++14", "-Wall", "-Wextra", "-Wconversion", "-Wsign-conversion", "-Werror"]
    build = subprocess.run(
        [cxx, *flags, "-I", _INCLUDE, "-I", _FAKE, str(src), "-o", str(tmp_path / "t")],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stderr
    run = subprocess.run([str(tmp_path / "t")], capture_output=True, text=True)
    assert run.returncode == 0
    assert run.stdout.splitlines() == [
        "failure: RR_VERIFIES(REQ-0) outside a running test; a suite, an Environment or main verifies nothing "
        "[RR-E103]",
        "requirement=REQ-1",
        "requirement=REQ-2",
        "failure: RR_VERIFIES(REQ-3): this test already verifies REQ-2 [RR-E101]",
        'failure: RR_VERIFIES("REQ-4,REQ-5"): names REQ-4, REQ-5; a test case verifies at most one requirement '
        "[RR-E101]",
        'failure: RR_VERIFIES("REQ-7 REQ-8"): names REQ-7, REQ-8; a test case verifies at most one requirement '
        "[RR-E101]",
        "requirement=REQ-9",
        'failure: RR_VERIFIES(""): not a requirement id [RR-E104]',
        'failure: RR_VERIFIES(""): not a requirement id [RR-E104]',
        "requirement=REQ-3",
        "requirement=REQ-3",  # recorded again in the next repetition
    ]


def test_two_ids_do_not_compile(tmp_path):
    cxx = os.environ.get("CXX") or shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
    if not cxx:
        pytest.skip("no C++ compiler available")
    src = tmp_path / "t.cc"
    src.write_text('#include "rr_gtest.h"\nint main() { RR_VERIFIES("REQ-1", "REQ-2"); }\n', encoding="utf-8")
    build = subprocess.run(
        [cxx, "-std=c++14", "-I", _INCLUDE, "-I", _FAKE, str(src), "-o", str(tmp_path / "t")],
        capture_output=True,
        text=True,
    )
    assert build.returncode != 0
    assert "RR_VERIFIES" in build.stderr
