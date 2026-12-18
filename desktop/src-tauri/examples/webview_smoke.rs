#[cfg(target_os = "macos")]
fn check_bootstrap_port(port: u32) -> Result<(), &'static str> {
    // MACH_PORT_NULL and MACH_PORT_DEAD cannot resolve AppKit services.
    if matches!(port, 0 | u32::MAX) {
        return Err("Native WebView smoke cannot start: invalid Mach bootstrap port. Run this check from Terminal in a logged-in macOS desktop session.");
    }
    Ok(())
}

#[cfg(target_os = "macos")]
fn main() -> Result<(), Box<dyn std::error::Error>> {
    extern "C" {
        static bootstrap_port: u32;
    }
    // SAFETY: libSystem initializes this mach_port_t before main. Read it
    // before starting threads or initializing AppKit in this standalone probe.
    check_bootstrap_port(unsafe { bootstrap_port })?;

    // AppKit registration and WebView construction can block before the
    // observer starts. Bound the whole standalone probe, including teardown.
    std::thread::spawn(|| {
        std::thread::sleep(std::time::Duration::from_secs(30));
        eprintln!(
            "Native WebView smoke exceeded 30 seconds during startup, observation or shutdown"
        );
        std::process::exit(1);
    });
    lixity_desktop_lib::webview_smoke::run()
}

#[cfg(all(test, target_os = "macos"))]
#[test]
fn reject_missing_bootstrap_without_treating_a_port_as_webview_success() {
    assert!(check_bootstrap_port(0).is_err());
    assert!(check_bootstrap_port(u32::MAX).is_err());
    assert!(check_bootstrap_port(0x103).is_ok());
}

#[cfg(not(target_os = "macos"))]
fn main() {
    eprintln!("The hidden native WebView smoke test currently requires macOS.");
    std::process::exit(1);
}
