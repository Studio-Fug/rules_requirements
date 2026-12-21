// SPDX-License-Identifier: AGPL-3.0-or-later
//
// rules_requirements traceability for googletest.
//
//   #include "rr_gtest.h"   // Bazel: deps = ["@rules_requirements//cc:gtest"]
//
//   TEST(Interlock, CutsHeaterAtLimit) {
//     RR_VERIFIES("REQ-4");            // the ONE requirement this test verifies
//     RR_LEVEL("sil");                  // optional: rigor this test provides
//     RR_ARTIFACT("firmware_build_id", kBuildId);  // optional: for staleness
//     ...
//   }
//
// googletest writes JUnit XML to $XML_OUTPUT_FILE under `bazel test` (or to
// --gtest_output=xml:PATH), and RecordProperty() values land on the test
// case — as <property> elements in current releases, as attributes in older
// ones; the rules_requirements JUnit ingestor reads both. The id is recorded
// as the "requirement" property (0.2 wrote "requirements"; ingest reads both
// names). It is a declared tag: which requirement the case verifies is decided
// by attribution.
//
// A test case verifies at most one requirement, so RR_VERIFIES takes exactly
// one id: RR_VERIFIES("A", "B") does not compile. At run time the test fails
// (ADD_FAILURE) instead of recording anything when the id is malformed
// (empty, or several separated by commas or whitespace: RR-E104 / RR-E101),
// when the test already verifies a different id (RR-E101), or when no test is
// running (SetUpTestSuite, an Environment, main: RR-E103).

#ifndef RULES_REQUIREMENTS_RR_GTEST_H_
#define RULES_REQUIREMENTS_RR_GTEST_H_

#include <string>
#include <vector>

#include "gtest/gtest.h"

namespace rules_requirements {

namespace internal {
// The id the running test has recorded ("" if none yet), read back from its
// own result: googletest clears that at the start of every test and of every
// --gtest_repeat repetition, so no state of ours can outlive the test.
inline std::string RecordedId(const ::testing::TestInfo& test) {
  const ::testing::TestResult* result = test.result();
  for (int i = 0; result != nullptr && i < result->test_property_count(); ++i) {
    const ::testing::TestProperty& property = result->GetTestProperty(i);
    if (std::string(property.key()) == "requirement") return property.value();
  }
  return "";
}

// The ids of a list separated by commas or whitespace, in order.
inline std::vector<std::string> Split(const std::string& list) {
  static const char kSeparators[] = ", \t\n\r\f\v";
  std::vector<std::string> out;
  std::string::size_type start = 0;
  while (start <= list.size()) {
    std::string::size_type end = list.find_first_of(kSeparators, start);
    if (end == std::string::npos) end = list.size();
    if (end > start) out.push_back(list.substr(start, end - start));
    start = end + 1;
  }
  return out;
}
}  // namespace internal

// Declares `id`, the ONE requirement the currently running test verifies.
inline void Verifies(const char* id) {
  const std::string given = id != nullptr ? id : "";
  const ::testing::TestInfo* test = ::testing::UnitTest::GetInstance()->current_test_info();
  if (test == nullptr) {
    ADD_FAILURE() << "RR_VERIFIES(" << given << ") outside a running test; a suite, an Environment or main "
                  << "verifies nothing [RR-E103]";
    return;
  }
  const std::vector<std::string> ids = internal::Split(given);
  if (ids.empty()) {
    ADD_FAILURE() << "RR_VERIFIES(\"" << given << "\"): not a requirement id [RR-E104]";
    return;
  }
  if (ids.size() > 1) {
    std::string names;
    for (const std::string& one : ids) names += (names.empty() ? "" : ", ") + one;
    ADD_FAILURE() << "RR_VERIFIES(\"" << given << "\"): names " << names
                  << "; a test case verifies at most one requirement [RR-E101]";
    return;
  }
  const std::string current = internal::RecordedId(*test);
  if (current == ids[0]) return;  // the same id again
  if (!current.empty()) {
    ADD_FAILURE() << "RR_VERIFIES(" << ids[0] << "): this test already verifies " << current << " [RR-E101]";
    return;
  }
  ::testing::Test::RecordProperty("requirement", ids[0]);
}

// Records the verification level (rigor) the current test provides.
inline void Level(const char* level) {
  ::testing::Test::RecordProperty("level", level);
}

// Records one key of the identity of the artifact under test.
inline void Artifact(const std::string& key, const std::string& value) {
  ::testing::Test::RecordProperty("artifact." + key, value);
}

}  // namespace rules_requirements

#define RR_VERIFIES(id) ::rules_requirements::Verifies(id)
#define RR_LEVEL(level) ::rules_requirements::Level(level)
#define RR_ARTIFACT(key, value) ::rules_requirements::Artifact(key, value)

#endif  // RULES_REQUIREMENTS_RR_GTEST_H_
