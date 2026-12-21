// SPDX-License-Identifier: AGPL-3.0-or-later
//
// Just enough of googletest's API for test_rr_gtest.py to compile rr_gtest.h
// without googletest: RecordProperty prints what it records (and keeps it on
// the running test's result), and ADD_FAILURE
// prints "failure: <message>".
#ifndef FAKE_GTEST_H_
#define FAKE_GTEST_H_

#include <cstdio>
#include <sstream>
#include <string>
#include <vector>

namespace testing {

struct TestProperty {
  std::string k, v;
  const char* key() const { return k.c_str(); }
  const char* value() const { return v.c_str(); }
};

struct TestResult {
  std::vector<TestProperty> properties;
  int test_property_count() const { return static_cast<int>(properties.size()); }
  const TestProperty& GetTestProperty(int i) const { return properties[static_cast<std::size_t>(i)]; }
};

struct TestInfo {
  const char* suite;
  const char* test;
  TestResult results{};
  const char* test_suite_name() const { return suite; }
  const char* name() const { return test; }
  const TestResult* result() const { return &results; }
};

struct TestSuite {};

class UnitTest {
 public:
  static UnitTest* GetInstance() {
    static UnitTest unit;
    return &unit;
  }
  const TestInfo* current_test_info() const { return info; }
  const TestSuite* current_test_suite() const { return nullptr; }
  const TestInfo* info = nullptr;
};

class Test {
 public:
  // Prints what it records, and records it on the running test's result.
  static void RecordProperty(const std::string& key, const std::string& value) {
    std::printf("%s=%s\n", key.c_str(), value.c_str());
    const TestInfo* info = UnitTest::GetInstance()->info;
    if (info != nullptr) const_cast<TestInfo*>(info)->results.properties.push_back({key, value});
  }
};

namespace internal {
// ADD_FAILURE() << ...: printed when the full expression ends.
class FakeFailure {
 public:
  template <typename T>
  FakeFailure& operator<<(const T& value) {
    message_ << value;
    return *this;
  }
  ~FakeFailure() { std::printf("failure: %s\n", message_.str().c_str()); }

 private:
  std::ostringstream message_;
};
}  // namespace internal

}  // namespace testing

#define ADD_FAILURE() ::testing::internal::FakeFailure()

#endif  // FAKE_GTEST_H_
