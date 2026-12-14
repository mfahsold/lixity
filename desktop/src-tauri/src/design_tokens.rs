//! Compile-time access to the shared design tokens.
//!
//! `design-tokens.css` is the canonical colour foundation for the bundled
//! dashboards, the staged Pages and this native shell. Embedding it with
//! `include_str!` keeps one source of truth: the values are parsed while the
//! crate builds, so the shell pays no runtime cost and cannot drift from the
//! web UI without a failed build.

const TOKENS: &str = include_str!("../../../src/lixity/ui/assets/design-tokens.css");

/// Value of a top-level `--name: value;` declaration, trimmed.
///
/// Only plain declarations are returned. A name that is referenced but never
/// defined yields `None`, which callers must treat as unavailable rather than
/// as a default colour.
pub(crate) fn value(name: &str) -> Option<&'static str> {
    let prefix = format!("{name}:");
    TOKENS.lines().find_map(|line| {
        line.trim_start()
            .strip_prefix(prefix.as_str())?
            .trim()
            .trim_end_matches(';')
            .into()
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_opaque_shell_backgrounds() {
        assert_eq!(value("--bg-light"), Some("#f2f4fa"));
        assert_eq!(value("--bg-dark"), Some("#0c1017"));
    }

    #[test]
    fn reads_semantic_tokens_verbatim() {
        // light-dark() pairs stay intact; resolving them is the caller's job.
        let flag = value("--flag").expect("flag token");
        assert!(flag.starts_with("light-dark("), "{flag}");
    }

    #[test]
    fn unknown_names_are_unavailable_not_defaulted() {
        assert_eq!(value("--does-not-exist"), None);
        assert_eq!(value("--bg"), Some("light-dark(var(--bg-light), var(--bg-dark))"));
    }
}
