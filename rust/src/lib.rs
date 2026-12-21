// SPDX-License-Identifier: AGPL-3.0-or-later
//! Requirements traceability for Rust tests.
//!
//! ```
//! #[test]
//! fn cutoff_at_limit() {
//!     rr::verifies!("REQ-4");                       // the ONE requirement this test verifies
//!     assert!(true);
//! }
//!
//! #[test]
//! fn cutoff_logged() {
//!     rr::verifies!("REQ-6"; level = "sil");        // ...optionally with a level
//!     assert!(true);
//! }
//! ```
//!
//! The id is a declared tag: which requirement the case verifies is decided by
//! attribution. A test case verifies at most one requirement, so the macro
//! takes exactly one id: `rr::verifies!("REQ-1", "REQ-2")` does not compile,
//! and a second call naming a different id in the same test panics
//! (`rr::verifies!(REQ-2): test already verifies REQ-1 [RR-E101]`), as does
//! one string naming several (`"REQ-1, REQ-2"`) or none.
//!
//! libtest has no stable machine-readable output, so traces are recorded out of
//! band: each call appends one JSON line to the file named by `$RR_TRACE_FILE`,
//! keyed by the test's name (libtest names each test thread after the test).
//! The `rr_rust_test` Bazel macro (or `rr wrap --format libtest -- <binary>`)
//! sets the variable, runs the binary, parses its output, and writes JUnit with
//! the traces attached. Without the variable the macro is a no-op, so plain
//! `cargo test` is unaffected.

use std::cell::RefCell;
use std::fs::OpenOptions;
use std::io::Write;

/// Declare the ONE entity id the running test verifies, optionally with a level.
#[macro_export]
macro_rules! verifies {
    ($id:expr) => {
        $crate::record($id, "")
    };
    ($id:expr; level = $level:expr) => {
        $crate::record($id, $level)
    };
}

fn escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out
}

/// The JSON trace line for one call (exposed for testing): one id, written
/// as `"requirement":"<id>"`.
pub fn trace_line(test: &str, id: &str, level: &str) -> String {
    let mut line = format!("{{\"test\":\"{}\",\"requirement\":\"{}\"", escape(test), escape(id));
    if !level.is_empty() {
        line.push_str(&format!(",\"level\":\"{}\"", escape(level)));
    }
    line.push_str("}\n");
    line
}

thread_local! {
    // (test name, id) declared by the test running on this thread. libtest
    // runs each test on a thread named after it; the name keys the entry so
    // a reused thread never carries one test's id into the next.
    static DECLARED: RefCell<Option<(String, String)>> = const { RefCell::new(None) };
}

/// Implementation of [`verifies!`]; call the macro instead.
///
/// Panics if `id` is not ONE id (empty, or several separated by commas or
/// whitespace), or if the running test already declared a different one.
pub fn record(id: &str, level: &str) {
    let parts: Vec<&str> = id.split(|c: char| c == ',' || c.is_whitespace()).filter(|p| !p.is_empty()).collect();
    match parts.as_slice() {
        [] => panic!("rr::verifies!({:?}): not a requirement id [RR-E104]", id),
        [_] => {}
        many => panic!(
            "rr::verifies!({}): names {}; a test case verifies at most one requirement [RR-E101]",
            id,
            many.join(", ")
        ),
    }
    let id = parts[0];
    let thread = std::thread::current();
    let test = thread.name().unwrap_or("");
    // libtest names each test's thread after the test. Where it runs tests on
    // the main thread instead (no threads, or its thread-limit fallback), the
    // name tells no test from the next: no guard then, and a second id still
    // reaches the evidence, where attribution quarantines the case.
    let guarded = !test.is_empty() && test != "main";
    let first = !guarded || DECLARED.with(|d| {
        let mut d = d.borrow_mut();
        match d.as_ref() {
            Some((t, prev)) if t == test => {
                if prev != id {
                    let prev = prev.clone();
                    drop(d);
                    panic!("rr::verifies!({}): test already verifies {} [RR-E101]", id, prev);
                }
                false
            }
            _ => {
                *d = Some((test.to_string(), id.to_string()));
                true
            }
        }
    });
    if !first {
        return; // the same id again: already recorded
    }
    let Ok(path) = std::env::var("RR_TRACE_FILE") else {
        return;
    };
    let line = trace_line(test, id, level);
    // One write() per line with O_APPEND keeps concurrent tests' lines intact.
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(path) {
        let _ = f.write_all(line.as_bytes());
    }
}
