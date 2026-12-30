//! Disposable macOS test of the real workspace WebView and IPC capability.

use crate::commands::DesktopState;
use crate::dirty_state::WindowDirtyFlags;
use crate::preferences::DesktopPreferences;
use crate::security::{
    bridge_init_script, is_allowed_external_url, random_token_hex, route_webview_navigation,
    DESKTOP_SECRET_HEADER,
};
use crate::sidecar::PythonSidecar;
use crate::window_chrome;
use std::collections::HashSet;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpListener;
use std::sync::mpsc::{self, Receiver, Sender};
use std::sync::Arc;
use std::time::{Duration, Instant};
use tauri::webview::NewWindowResponse;
use tauri::{ActivationPolicy, AppHandle, Manager, Url, WebviewUrl, WebviewWindowBuilder};

const PAGE: &str = include_str!("../test-fixtures/webview-smoke.html");
const ENVIRONMENT: &str = concat!(
    r#"{"ok":true,"schema_version":"lixity-desktop-env/1","#,
    r#""app":{"version":"0.0.0-smoke","desktop_mode":true}}"#
);
const PAGE_LOAD_TIMEOUT: Duration = Duration::from_secs(5);
const TIMEOUT: Duration = Duration::from_secs(15);

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
enum Observation {
    PageLoaded,
    Bridge,
    SameWindowLink,
    LicenseLink,
    CommercialLicenseLink,
    WebContentTerminated,
    Failure,
}

#[tauri::command]
fn get_preferences() -> &'static str {
    "Rust IPC reached"
}

#[tauri::command]
fn set_preference(
    window: tauri::WebviewWindow,
    key: String,
    value: serde_json::Value,
) -> Result<&'static str, String> {
    // Exercise the real window update without touching the user's preferences.
    let mut prefs = DesktopPreferences::default();
    prefs.apply_update(&key, value)?;
    crate::commands::apply_display_preference(window.app_handle(), &key, &prefs);
    // Returning the native appearance lets the page check both layers.
    let theme = window.theme().map_err(|error| error.to_string())?;
    Ok(if theme == tauri::Theme::Dark {
        "dark"
    } else {
        "light"
    })
}

#[tauri::command]
fn audio_capture_start_recording(max_duration_seconds: Option<u32>) -> Option<u32> {
    // Verify the bridge argument without starting the microphone.
    max_duration_seconds
}

#[tauri::command]
fn open_external_url(url: String) -> Result<(), String> {
    is_allowed_external_url(&url).map(|_| ())
}

fn serve_fixture(listener: TcpListener, secret: &str, observed: Sender<Observation>) {
    let mut served_page = false;
    for mut stream in listener.incoming().map_while(Result::ok) {
        if stream
            .set_read_timeout(Some(Duration::from_secs(2)))
            .is_err()
        {
            continue;
        }
        let mut first_line = String::new();
        let mut request = BufReader::new(&mut stream).take(4096);
        if request.read_line(&mut first_line).is_err() {
            continue;
        }
        let mut parts = first_line.split_whitespace();
        if parts.next() != Some("GET") {
            continue;
        }
        let mut authenticated = false;
        // Consume the entire bounded header before writing any response.
        // Closing with unread request bytes can reset the connection.
        let mut complete = false;
        for line in request.lines().map_while(Result::ok) {
            if line.is_empty() {
                complete = true;
                break;
            }
            if line.split_once(':').is_some_and(|(name, value)| {
                name.eq_ignore_ascii_case(DESKTOP_SECRET_HEADER) && value.trim() == secret
            }) {
                authenticated = true;
            }
        }
        if !complete {
            continue;
        }
        let (status, content_type, body, result) = match parts.next() {
            Some("/") => {
                let first = !served_page;
                served_page = true;
                (
                    "200 OK",
                    "text/html",
                    PAGE,
                    first.then_some(Observation::PageLoaded),
                )
            }
            Some("/bridge-ok") => ("200 OK", "text/html", "", Some(Observation::Bridge)),
            Some("/bridge-failed") => ("200 OK", "text/html", "", Some(Observation::Failure)),
            Some("/api/desktop/environment?probe_zotero=1") => {
                if authenticated {
                    ("200 OK", "application/json", ENVIRONMENT, None)
                } else {
                    ("403 Forbidden", "text/html", "", None)
                }
            }
            _ => ("404 Not Found", "text/html", "", None),
        };
        let response = write!(
            stream,
            "HTTP/1.1 {status}\r\nConnection: close\r\nContent-Type: {content_type}; charset=utf-8\r\n\
             Content-Security-Policy: default-src 'none'; script-src 'nonce-ipc-smoke'; \
             connect-src 'self' ipc: http://ipc.localhost https://ipc.localhost\r\n\
             Content-Length: {}\r\n\r\n{body}",
            body.len(),
        );
        if let Some(observation) = result {
            let outcome = if response.is_ok() {
                observation
            } else {
                Observation::Failure
            };
            if observed.send(outcome).is_err() {
                break;
            }
        } else if response.is_err() {
            eprintln!("Native WebView fixture response interrupted");
        }
    }
}

fn record_link(url: &Url, observed: &Sender<Observation>) {
    let observation = match url.as_str() {
        "https://github.com/mfahsold/lixity/blob/main/LICENSE" => Observation::LicenseLink,
        "https://github.com/mfahsold/lixity/blob/main/docs/LICENSING.md#when-to-talk-to-the-maintainer" => {
            Observation::CommercialLicenseLink
        }
        "https://example.org/contact" => Observation::SameWindowLink,
        _ => Observation::Failure,
    };
    if observed.send(observation).is_err() {
        eprintln!("Native WebView observer closed before link delivery");
    }
}

fn fail_fast(handle: &AppHandle, message: &str) -> ! {
    eprintln!("{message}");
    handle.exit(1);
    // Under a restricted sandbox, WebKit XPC teardown can stall AppKit's loop;
    // exit deterministically after a short grace window so automation does not hang.
    std::thread::sleep(Duration::from_millis(250));
    std::process::exit(1);
}

fn watch_observations(handle: AppHandle, receiver: Receiver<Observation>) {
    let required = HashSet::from([
        Observation::Bridge,
        Observation::LicenseLink,
        Observation::CommercialLicenseLink,
        Observation::SameWindowLink,
    ]);
    let mut observed = HashSet::new();
    let mut page_loaded = false;
    let started = Instant::now();
    let page_deadline = started + PAGE_LOAD_TIMEOUT;
    let total_deadline = started + TIMEOUT;

    loop {
        let deadline = if page_loaded {
            total_deadline
        } else {
            page_deadline.min(total_deadline)
        };
        let remaining = deadline.saturating_duration_since(Instant::now());
        if remaining.is_zero() {
            break;
        }
        let Ok(event) = receiver.recv_timeout(remaining) else {
            break;
        };
        if event == Observation::WebContentTerminated {
            fail_fast(
                &handle,
                "Native WebView smoke failed fast: WKWebView WebContent process terminated \
                 (restricted sandbox or non-Aqua macOS session).",
            );
        }
        if event == Observation::PageLoaded {
            page_loaded = true;
            continue;
        }
        if !observed.insert(event) {
            observed.insert(Observation::Failure);
            break;
        }
        if event == Observation::Failure || observed == required {
            break;
        }
    }

    if !page_loaded {
        fail_fast(
            &handle,
            "Native WebView smoke failed fast: WKWebView did not load the local fixture \
             within 5s (restricted sandbox or non-Aqua macOS session).",
        );
    }

    let title_matches = handle
        .get_webview_window("main")
        .and_then(|window| window.title().ok())
        .as_deref()
        == Some("A synthetic project — Lixity");
    let expected_dirty = WindowDirtyFlags {
        editor: false,
        research: true,
        voice_review: true,
        unsaved_take: true,
    };
    let dirty_matches = handle
        .try_state::<DesktopState>()
        .is_some_and(|state| state.dirty.window_dirty_flags("main") == expected_dirty);

    if observed == required && title_matches && dirty_matches {
        println!(
            "Native WebView smoke passed: appearance, zoom, authenticated runtime IPC, \
             dirty-state isolation, recording status, macOS quit hook and external links."
        );
        handle.exit(0);
    } else {
        eprintln!(
            "Native WebView smoke failed: observed={observed:?} \
             title_matches={title_matches} dirty_matches={dirty_matches}"
        );
        handle.exit(1);
    }
}

/// Exercise production navigation and runtime IPC against synthetic loopback data.
pub fn run() -> Result<(), Box<dyn std::error::Error>> {
    let listener = TcpListener::bind("127.0.0.1:0")?;
    let port = listener.local_addr()?.port();
    let origin = Url::parse(&format!("http://127.0.0.1:{port}/"))?;
    let (sender, receiver) = mpsc::channel();
    let fixture_sender = sender.clone();
    let terminated_sender = sender.clone();
    let secret = random_token_hex();
    let sidecar = Arc::new(PythonSidecar::fixture(port, &secret));
    std::thread::spawn(move || serve_fixture(listener, &secret, fixture_sender));

    tauri::Builder::default()
        .plugin(crate::desktop_opener_plugin())
        .manage(window_chrome::ThemePreference::default())
        .on_web_content_process_terminate(move |_| {
            if terminated_sender
                .send(Observation::WebContentTerminated)
                .is_err()
            {
                eprintln!("Native WebView observer closed before termination notice");
            }
        })
        .on_window_event(|window, event| {
            // Only forward appearance events. Closing a fixture must never save
            // the dimensions of its hidden window as the user's geometry.
            if matches!(event, tauri::WindowEvent::ThemeChanged(_)) {
                crate::handle_window_event(window, event);
            }
        })
        .manage(DesktopState {
            sidecar,
            dirty: Default::default(),
            reveal: Default::default(),
            recorder: Default::default(),
            app_version: "smoke".to_string(),
            locale: "en".to_string(),
        })
        .invoke_handler(tauri::generate_handler![
            get_preferences,
            set_preference,
            open_external_url,
            crate::commands::set_dirty_state,
            crate::commands::get_runtime_environment,
            crate::commands::set_workspace_title,
            crate::commands::audio_capture_status,
            audio_capture_start_recording,
        ])
        .setup(move |app| {
            app.set_activation_policy(ActivationPolicy::Accessory);
            if !crate::macos_quit::install(app.handle()) {
                return Err("Could not register macOS applicationShouldTerminate: hook".into());
            }
            let navigation = sender.clone();
            let popup = sender.clone();
            let window = window_chrome::native_title_bar(WebviewWindowBuilder::new(
                app,
                "main",
                WebviewUrl::External(origin),
            ))
            .visible(false)
            .incognito(true)
            .initialization_script(bridge_init_script("macos", "smoke"))
            .on_navigation(move |url| {
                route_webview_navigation(url, port, |external| record_link(external, &navigation))
            })
            .on_new_window(move |url, _| {
                if route_webview_navigation(&url, port, |external| record_link(external, &popup)) {
                    NewWindowResponse::Allow
                } else {
                    NewWindowResponse::Deny
                }
            })
            .build()?;
            window_chrome::apply_backdrop(&window, None);
            let handle = app.handle().clone();
            std::thread::spawn(move || watch_observations(handle, receiver));
            Ok(())
        })
        .run(crate::desktop_context())?;
    Ok(())
}
