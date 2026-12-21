// SPDX-License-Identifier: AGPL-3.0-or-later

#[test]
fn verifies_is_traced() {
    rr::verifies!("REQ-4"; level = "sil");
    assert_eq!(4 * 4, 16);
}

// A test case verifies at most one requirement (0.4): two ids in one call do
// not compile (`verifies!` has one id arm), and a second, different id panics
// (RR-E101). The panic is expected here, so the case passes and declares the
// first id alone (declared_ids_check asserts no case declares two).
#[test]
#[should_panic(expected = "rr::verifies!(REQ-1): test already verifies REQ-4 [RR-E101]")]
fn second_id_panics() {
    rr::verifies!("REQ-4");
    rr::verifies!("REQ-4"); // the same id again: no-op
    rr::verifies!("REQ-1");
}

// Built at run time: a literal list is already refused statically, by the
// annotation scan (multi-verifies-annotation).
const TWO_IDS: &str = "REQ-1, REQ-2";

#[test]
#[should_panic(expected = "names REQ-1, REQ-2; a test case verifies at most one requirement [RR-E101]")]
fn id_list_panics() {
    rr::verifies!(TWO_IDS);
}

#[test]
#[ignore = "demonstrates skipped tests"]
fn ignored_test() {
    rr::verifies!("REQ-4");
}

#[test]
fn trace_line_is_json() {
    assert_eq!(rr::trace_line("t", "REQ-1", ""), "{\"test\":\"t\",\"requirement\":\"REQ-1\"}\n");
    assert_eq!(
        rr::trace_line("a::b", "q\"x", "sil"),
        "{\"test\":\"a::b\",\"requirement\":\"q\\\"x\",\"level\":\"sil\"}\n"
    );
}
