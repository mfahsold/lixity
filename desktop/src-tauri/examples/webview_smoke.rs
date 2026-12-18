#[cfg(target_os = "macos")]
fn main() -> Result<(), Box<dyn std::error::Error>> {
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

#[cfg(not(target_os = "macos"))]
fn main() {
    eprintln!("The hidden native WebView smoke test currently requires macOS.");
    std::process::exit(1);
}
