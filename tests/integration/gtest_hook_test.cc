// SPDX-License-Identifier: AGPL-3.0-or-later
#include "gtest/gtest-spi.h"
#include "rr_gtest.h"

TEST(GtestHook, VerifiesIsTraced) {
  RR_VERIFIES("REQ-3");
  RR_LEVEL("sil");
  EXPECT_EQ(3 * 3, 9);
}

// Built at run time: a literal list is already refused statically, by the
// annotation scan (multi-verifies-annotation).
constexpr char kTwoIds[] = "REQ-1, REQ-2";

// A test case verifies at most one requirement (0.4): a second, different id
// or a list fails the test (RR-E101), and only the first id is recorded. The
// failures are expected here, so this case passes and declares REQ-3 alone
// (declared_ids_check asserts no case declares two).
TEST(GtestHook, SecondIdFailsTheTest) {
  RR_VERIFIES("REQ-3");
  RR_VERIFIES("REQ-3");  // the same id again: no-op
  EXPECT_NONFATAL_FAILURE(RR_VERIFIES("REQ-1"), "this test already verifies REQ-3 [RR-E101]");
  EXPECT_NONFATAL_FAILURE(RR_VERIFIES(kTwoIds),
                          "names REQ-1, REQ-2; a test case verifies at most one requirement [RR-E101]");
  EXPECT_NONFATAL_FAILURE(RR_VERIFIES(" "), "not a requirement id [RR-E104]");
}

TEST(GtestHook, UntracedTestHasNoIds) { EXPECT_TRUE(true); }
