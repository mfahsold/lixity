//! Lixity cross-platform Rust desktop host (macOS, Windows, Linux).
#![deny(clippy::undocumented_unsafe_blocks)]

pub mod audio_capture;
pub mod commands;
mod design_tokens;
mod desktop_state;
pub mod dirty_state;
pub mod downloads;
#[cfg(target_os = "macos")]
mod macos_quit;
pub mod menu;
pub mod preferences;
pub mod recent;
pub mod security;
pub mod sidecar;
pub mod updater;
mod window_chrome;
pub mod window_state;

use audio_capture::InteractiveRecorder;
use commands::{spawn_desktop_window, DesktopState, WindowLaunchSpec};
use dirty_state::{
    AudioJobStatus, CloseAttempt, CloseRequest, DirtyRegistry, QuitAttempt, QuitRequest,
};
use downloads::RevealAllowlist;
use menu::{build_app_menu, labels_for_locale, recent_menu_path, MenuLabels, RECENT_MENU_PREFIX};
use preferences::{load_preferences, MenuZoom, ZOOM_STEP};
use recent::list_recent;
use sidecar::{log_desktop_event, PythonSidecar};
use std::collections::VecDeque;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use tauri::{
    AppHandle, CloseRequestApi, DragDropEvent, Manager, RunEvent, State, WebviewUrl, WebviewWindow,
    WebviewWindowBuilder, WindowEvent,
};
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons, MessageDialogKind};
use tauri_plugin_opener::OpenerExt;
use window_state::{save_window_geometry, WindowGeometry};

#[cfg(all(target_os = "macos", feature = "webview-smoke"))]
pub mod webview_smoke;

fn detect_system_locale() -> String {
    for key in ["LIXITY_LANG", "LC_ALL", "LC_MESSAGES", "LANG"] {
        if let Ok(val) = std::env::var(key) {
            let trimmed = val.trim();
            if !trimmed.is_empty() && trimmed != "C" && trimmed != "POSIX" {
                return trimmed.to_string();
            }
        }
    }
    "en".to_string()
}

fn startup_project_from_args() -> Option<PathBuf> {
    std::env::args_os()
        .skip(1)
        .map(PathBuf::from)
        .find(|p| is_openable_project_path(p))
}

fn is_openable_project_path(path: &Path) -> bool {
    if !path.exists() {
        return false;
    }
    if path.is_dir() {
        return true;
    }
    if path.file_name().and_then(|n| n.to_str()) == Some("lixity.toml") {
        return true;
    }
    matches!(
        path.extension()
            .and_then(|e| e.to_str())
            .map(str::to_ascii_lowercase)
            .as_deref(),
        Some("md" | "markdown" | "txt")
    )
}

fn find_target_workspace_window(
    app: &AppHandle,
    preferred_label: Option<&str>,
) -> Option<WebviewWindow> {
    let windows = app.webview_windows();
    preferred_label
        .filter(|label| *label != "splashscreen")
        .and_then(|label| windows.get(label))
        .or_else(|| {
            windows
                .values()
                .find(|w| w.label() != "splashscreen" && w.is_focused().unwrap_or(false))
        })
        .or_else(|| windows.get("main"))
        .or_else(|| windows.values().find(|w| w.label() != "splashscreen"))
        .cloned()
}

#[derive(Default)]
struct OpenPathRequests(Mutex<VecDeque<(Option<String>, PathBuf)>>);

impl OpenPathRequests {
    fn enqueue(&self, label: Option<&str>, path: PathBuf) {
        self.0
            .lock()
            .unwrap()
            .push_back((label.map(str::to_owned), path));
    }

    fn take(&self, label: &str) -> Option<PathBuf> {
        let mut requests = self.0.lock().unwrap();
        let index = requests
            .iter()
            .position(|(target, _)| target.as_deref().is_none_or(|target| target == label))?;
        requests.remove(index).map(|(_, path)| path)
    }

    fn release_window(&self, label: &str) -> bool {
        let mut released = false;
        for (target, _) in self.0.lock().unwrap().iter_mut() {
            if target.as_deref() == Some(label) {
                *target = None;
                released = true;
            }
        }
        released
    }
}

fn signal_pending_paths<E>(mut notify: impl FnMut() -> Result<(), E>) -> Result<(), &'static str> {
    // Retry only the wake-up. The path stays queued until take_open_path consumes it.
    if notify().is_ok() {
        return Ok(());
    }
    notify().map_err(|_| "event=desktop_open_path_notification_failed")
}

fn notify_open_paths(window: &WebviewWindow) {
    if let Err(event) = signal_pending_paths(|| {
        window.eval("window.dispatchEvent(new Event('lixity:desktop-open-path'));")
    }) {
        log_desktop_event("WARN", event);
    }
}

fn queue_open_path(app: &AppHandle, preferred_label: Option<&str>, path: PathBuf) {
    let target = find_target_workspace_window(app, preferred_label);
    app.state::<OpenPathRequests>()
        .enqueue(target.as_ref().map(WebviewWindow::label), path);
    if let Some(window) = target {
        notify_open_paths(&window);
    }
}

#[tauri::command]
fn take_open_path(
    window: WebviewWindow,
    requests: State<'_, OpenPathRequests>,
    state: State<'_, DesktopState>,
) -> Option<String> {
    let path = requests.take(window.label())?;
    state.reveal.allow(&path);
    Some(path.to_string_lossy().into_owned())
}

fn dispatch_dom_event_to_window(
    app: &AppHandle,
    preferred_label: Option<&str>,
    event_name: &str,
    detail: &str,
) {
    if let Some(window) = find_target_workspace_window(app, preferred_label) {
        dispatch_desktop_event(&window, event_name, detail);
    }
}

fn send_desktop_event<E>(
    event_name: &str,
    detail: impl serde::Serialize,
    evaluate: impl FnOnce(String) -> Result<(), E>,
) -> Result<(), &'static str> {
    let encoded =
        serde_json::to_string(&detail).map_err(|_| "event=desktop_event_encoding_failed")?;
    evaluate(format!(
        "window.dispatchEvent(new CustomEvent({event_name:?}, {{ detail: {encoded} }}));"
    ))
    .map_err(|_| "event=desktop_event_dispatch_failed")
}

fn dispatch_desktop_event(window: &WebviewWindow, event_name: &str, detail: impl serde::Serialize) {
    if let Err(event) = send_desktop_event(event_name, detail, |script| window.eval(script)) {
        log_desktop_event("WARN", event);
    }
}

fn apply_menu_zoom(app: &AppHandle, change: MenuZoom) {
    match change.save() {
        Ok(Some(zoom)) => window_chrome::zoom_workspaces(app, zoom),
        Ok(None) => {}
        Err(_) => log_desktop_event("WARN", "Could not save the desktop zoom preference"),
    }
}

#[derive(Debug)]
pub(crate) enum StartupFailure {
    RuntimeMissing,
    RuntimeClient,
    RuntimeLaunch(std::io::ErrorKind),
    RuntimeReadiness,
    WorkspaceWindow,
}

impl StartupFailure {
    fn message<'a>(&self, labels: &'a MenuLabels) -> &'a str {
        match self {
            Self::RuntimeMissing => &labels.startup_runtime_missing,
            Self::RuntimeClient | Self::RuntimeLaunch(_) | Self::RuntimeReadiness => {
                &labels.startup_runtime_failed
            }
            Self::WorkspaceWindow => &labels.startup_window_failed,
        }
    }

    fn diagnostic(&self) -> String {
        // Subprocess and WebView errors may include local paths or handshake URLs.
        let phase = match self {
            Self::RuntimeMissing => "runtime-files",
            Self::RuntimeClient => "runtime-client",
            Self::RuntimeLaunch(_) => "runtime-launch",
            Self::RuntimeReadiness => "runtime-readiness",
            Self::WorkspaceWindow => "workspace-window",
        };
        let mut entry = format!("event=desktop_startup_failed phase={phase}");
        if let Self::RuntimeLaunch(kind) = self {
            entry.push_str(&format!(" kind={kind:?}"));
        }
        entry
    }
}

fn show_fatal_startup_error(app: &AppHandle, locale: &str, failure: StartupFailure) {
    log_desktop_event("ERROR", &failure.diagnostic());
    let labels = labels_for_locale(locale);
    let dialog = app
        .dialog()
        .message(failure.message(&labels))
        .title("Lixity")
        .kind(MessageDialogKind::Error)
        .buttons(MessageDialogButtons::OkCancelCustom(
            labels.item_open_logs,
            labels.item_quit.clone(),
        ));
    let dialog = match app.get_webview_window("splashscreen") {
        Some(splash) => dialog.parent(&splash),
        None => dialog,
    };
    let handle = app.clone();
    dialog.show(move |open_logs| {
        if open_logs && commands::open_logs_folder(handle.clone()).is_err() {
            log_desktop_event("WARN", "event=desktop_startup_logs_unavailable");
            let exit_handle = handle.clone();
            handle
                .dialog()
                .message(labels.startup_logs_unavailable)
                .title("Lixity")
                .kind(MessageDialogKind::Error)
                .buttons(MessageDialogButtons::OkCustom(labels.item_quit))
                .show(move |_| exit_handle.exit(1));
        } else {
            handle.exit(1);
        }
    });
}

fn handle_menu_event(app: &AppHandle, id: &str) {
    if id.starts_with(RECENT_MENU_PREFIX) {
        if let Some(path) = recent_menu_path(id, &list_recent()) {
            queue_open_path(app, None, PathBuf::from(path));
        }
        return;
    }
    match id {
        "help-documentation" => {
            if app
                .opener()
                .open_url("https://lixity.de/", None::<&str>)
                .is_err()
            {
                log_desktop_event("WARN", "event=desktop_help_open_failed");
            }
        }
        "tools-open-logs" => {
            if commands::open_logs_folder(app.clone()).is_err() {
                log_desktop_event("WARN", "event=desktop_logs_open_failed");
                let labels = labels_for_locale(&detect_system_locale());
                app.dialog()
                    .message(labels.startup_logs_unavailable)
                    .title("Lixity")
                    .kind(MessageDialogKind::Error)
                    .show(|_| {});
            }
        }
        "app-quit" => {
            request_app_quit(app);
        }
        "file-new-window" => {
            open_fresh_window_async(app.clone(), None);
        }
        "view-zoom-in" => apply_menu_zoom(app, MenuZoom::Step(ZOOM_STEP)),
        "view-zoom-out" => apply_menu_zoom(app, MenuZoom::Step(-ZOOM_STEP)),
        "view-zoom-reset" => apply_menu_zoom(app, MenuZoom::Reset),
        _ => {
            dispatch_dom_event_to_window(app, None, "lixity:desktop-menu", id);
        }
    }
}

#[derive(Debug, PartialEq, Eq)]
enum CloseAction {
    Close,
    CheckAudio,
    ConfirmWork,
    ConfirmUnavailableAudio,
}

fn close_action(
    window_has_work: bool,
    other_workspace_remains: bool,
    audio_status: Option<AudioJobStatus>,
) -> CloseAction {
    if window_has_work {
        return CloseAction::ConfirmWork;
    }
    if other_workspace_remains {
        return CloseAction::Close;
    }
    match audio_status {
        None => CloseAction::CheckAudio,
        Some(AudioJobStatus::Idle) => CloseAction::Close,
        Some(AudioJobStatus::Active) => CloseAction::ConfirmWork,
        Some(AudioJobStatus::Unavailable) => CloseAction::ConfirmUnavailableAudio,
    }
}

fn resume_after_audio_check(window: tauri::Window, state: &DesktopState, attempt: CloseAttempt) {
    let sidecar = Arc::clone(&state.sidecar);
    let dirty = Arc::clone(&state.dirty);
    tauri::async_runtime::spawn(async move {
        let check = tauri::async_runtime::spawn_blocking(move || sidecar.has_active_audio_jobs());
        let status = match check.await {
            Ok(Some(false)) => AudioJobStatus::Idle,
            Ok(Some(true)) => AudioJobStatus::Active,
            Ok(None) | Err(_) => AudioJobStatus::Unavailable,
        };
        // Replay the close event so it evaluates the current editor, recording and windows.
        if dirty.audio_checked(window.label(), &attempt, status) && window.close().is_err() {
            dirty.cancel_close(window.label(), &attempt);
        }
    });
}

fn confirm_window_close(
    window: &tauri::Window,
    state: &DesktopState,
    attempt: CloseAttempt,
    audio_unavailable: bool,
) {
    let labels = labels_for_locale(&state.locale);
    let message = if audio_unavailable {
        labels.close_guard_audio_unavailable
    } else {
        labels.close_guard_body
    };
    let closing_window = window.clone();
    let dirty = Arc::clone(&state.dirty);
    window
        .dialog()
        .message(message)
        .title(labels.close_guard_title)
        .kind(MessageDialogKind::Warning)
        .buttons(MessageDialogButtons::OkCancelCustom(
            labels.close_guard_confirm,
            labels.close_guard_cancel,
        ))
        .parent(window)
        .show(move |confirmed| {
            let label = closing_window.label();
            if confirmed {
                if dirty.confirm_close(label, &attempt) && closing_window.close().is_err() {
                    dirty.cancel_close(label, &attempt);
                }
            } else {
                dirty.cancel_close(label, &attempt);
            }
        });
}

#[derive(Debug, PartialEq, Eq)]
enum QuitAction {
    Quit,
    CheckAudio,
    ConfirmWork,
    ConfirmUnavailableAudio,
}

fn quit_action(app_has_work: bool, audio_status: Option<AudioJobStatus>) -> QuitAction {
    if app_has_work {
        return QuitAction::ConfirmWork;
    }
    match audio_status {
        None => QuitAction::CheckAudio,
        Some(AudioJobStatus::Idle) => QuitAction::Quit,
        Some(AudioJobStatus::Active) => QuitAction::ConfirmWork,
        Some(AudioJobStatus::Unavailable) => QuitAction::ConfirmUnavailableAudio,
    }
}

fn persist_open_main_geometry(app: &AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        persist_main_window_geometry(&window.as_ref().window());
    }
}

fn finish_app_quit(app: &AppHandle, state: &DesktopState, attempt: &QuitAttempt) {
    if !state.dirty.commit_quit(attempt) {
        return;
    }
    let handle = app.clone();
    let scheduled = app.run_on_main_thread(move || {
        persist_open_main_geometry(&handle);
        handle.exit(0);
    });
    if scheduled.is_err() {
        app.exit(0);
    }
}

fn check_audio_for_quit(app: AppHandle, state: &DesktopState, attempt: QuitAttempt) {
    let sidecar = Arc::clone(&state.sidecar);
    let dirty = Arc::clone(&state.dirty);
    tauri::async_runtime::spawn(async move {
        let check = tauri::async_runtime::spawn_blocking(move || sidecar.has_active_audio_jobs());
        let status = match check.await {
            Ok(Some(false)) => AudioJobStatus::Idle,
            Ok(Some(true)) => AudioJobStatus::Active,
            Ok(None) | Err(_) => AudioJobStatus::Unavailable,
        };
        let handle = app.clone();
        let resume_attempt = attempt.clone();
        let scheduled = app.run_on_main_thread(move || {
            if let Some(state) = handle.try_state::<DesktopState>() {
                if state.dirty.is_quit_pending(&resume_attempt) {
                    evaluate_app_quit(&handle, &state, resume_attempt, Some(status));
                }
            }
        });
        if scheduled.is_err() {
            dirty.cancel_quit(&attempt);
        }
    });
}

fn confirm_app_quit(
    app: &AppHandle,
    state: &DesktopState,
    attempt: QuitAttempt,
    audio_unavailable: bool,
) {
    let labels = labels_for_locale(&state.locale);
    let message = if audio_unavailable {
        labels.quit_guard_audio_unavailable
    } else {
        labels.quit_guard_body
    };
    let dialog = app
        .dialog()
        .message(message)
        .title(labels.quit_guard_title)
        .kind(MessageDialogKind::Warning)
        .buttons(MessageDialogButtons::OkCancelCustom(
            labels.quit_guard_confirm,
            labels.quit_guard_cancel,
        ));
    let dialog = match find_target_workspace_window(app, None) {
        Some(parent) => dialog.parent(&parent),
        None => dialog,
    };
    let handle = app.clone();
    let dirty = Arc::clone(&state.dirty);
    dialog.show(move |confirmed| {
        if confirmed {
            if let Some(state) = handle.try_state::<DesktopState>() {
                finish_app_quit(&handle, &state, &attempt);
            } else {
                handle.exit(0);
            }
        } else {
            dirty.cancel_quit(&attempt);
        }
    });
}

fn evaluate_app_quit(
    app: &AppHandle,
    state: &DesktopState,
    attempt: QuitAttempt,
    audio_status: Option<AudioJobStatus>,
) {
    let app_has_work = state.dirty.any_dirty() || state.recorder.has_active_capture();
    match quit_action(app_has_work, audio_status) {
        QuitAction::Quit => finish_app_quit(app, state, &attempt),
        QuitAction::CheckAudio => check_audio_for_quit(app.clone(), state, attempt),
        QuitAction::ConfirmWork => confirm_app_quit(app, state, attempt, false),
        QuitAction::ConfirmUnavailableAudio => confirm_app_quit(app, state, attempt, true),
    }
}

pub(crate) fn request_app_quit(app: &AppHandle) {
    let Some(state) = app.try_state::<DesktopState>() else {
        app.exit(0);
        return;
    };
    let QuitRequest::Start(attempt) = state.dirty.begin_quit() else {
        return;
    };
    evaluate_app_quit(app, &state, attempt, None);
}

#[cfg(target_os = "macos")]
pub(crate) fn should_allow_immediate_macos_terminate(app: &AppHandle) -> bool {
    match app.try_state::<DesktopState>() {
        Some(state) => state.dirty.is_quitting(),
        None => true,
    }
}

fn handle_close_request(window: &tauri::Window, api: &CloseRequestApi) {
    let Some(state) = window.try_state::<DesktopState>() else {
        return;
    };
    let label = window.label();
    let (attempt, audio_status) = match state.dirty.request_close(label) {
        CloseRequest::Evaluate(attempt, audio_status) => (attempt, audio_status),
        CloseRequest::Authorized => {
            persist_main_window_geometry(window);
            return;
        }
        CloseRequest::KeepOpen => {
            api.prevent_close();
            return;
        }
    };
    let window_has_work = state.dirty.is_window_dirty(label) || state.recorder.owns_capture(label);
    let other_workspace_remains =
        window.app_handle().webview_windows().keys().any(|other| {
            other != label && other != "splashscreen" && !state.dirty.is_closing(other)
        });
    let action = close_action(window_has_work, other_workspace_remains, audio_status);
    match action {
        CloseAction::Close => {
            if state.dirty.commit_close(label, &attempt) {
                persist_main_window_geometry(window);
            } else {
                api.prevent_close();
            }
        }
        CloseAction::CheckAudio => {
            api.prevent_close();
            resume_after_audio_check(window.clone(), &state, attempt);
        }
        CloseAction::ConfirmWork | CloseAction::ConfirmUnavailableAudio => {
            api.prevent_close();
            confirm_window_close(
                window,
                &state,
                attempt,
                action == CloseAction::ConfirmUnavailableAudio,
            );
        }
    }
}

fn handle_window_event(window: &tauri::Window, event: &WindowEvent) {
    if window.label() == "splashscreen" {
        return;
    }
    match event {
        WindowEvent::DragDrop(DragDropEvent::Drop { paths, .. }) => {
            if let Some(target) = paths.iter().find(|p| is_openable_project_path(p)) {
                queue_open_path(window.app_handle(), Some(window.label()), target.clone());
            }
        }
        WindowEvent::CloseRequested { api, .. } => handle_close_request(window, api),
        WindowEvent::ThemeChanged(theme) => {
            if let Some(workspace) = window.get_webview_window(window.label()) {
                window_chrome::apply_backdrop(&workspace, Some(*theme));
            }
        }
        WindowEvent::Destroyed => {
            if let Some(state) = window.try_state::<DesktopState>() {
                state.recorder.discard_window(window.label());
                state.dirty.remove_window(window.label());
            }
        }
        _ => {}
    }
}

fn persist_main_window_geometry(window: &tauri::Window) {
    if window.label() != "main" {
        return;
    }
    let scale = window.scale_factor().unwrap_or(1.0).max(0.5);
    let maximized = window.is_maximized().unwrap_or(false);
    let Ok(size) = window.inner_size() else {
        return;
    };
    let logical_size = size.to_logical::<f64>(scale);
    let (x, y) = window
        .outer_position()
        .ok()
        .map(|pos| {
            let logical = pos.to_logical::<f64>(scale);
            (Some(logical.x), Some(logical.y))
        })
        .unwrap_or((None, None));
    save_window_geometry(WindowGeometry {
        schema_version: String::new(),
        width: logical_size.width,
        height: logical_size.height,
        x,
        y,
        maximized,
    });
}

fn open_fresh_window_async(app: AppHandle, explicit_label: Option<&'static str>) {
    tauri::async_runtime::spawn(async move {
        if let Some(state) = app.try_state::<DesktopState>() {
            let sidecar = Arc::clone(&state.sidecar);
            let version = state.app_version.clone();
            let port = state.sidecar.port;
            if let Ok(Ok(nonce)) =
                tauri::async_runtime::spawn_blocking(move || sidecar.mint_handshake_nonce()).await
            {
                if spawn_desktop_window(
                    &app,
                    WindowLaunchSpec {
                        port,
                        nonce: &nonce,
                        workspace_url: "/",
                        title: "Lixity",
                        app_version: &version,
                        explicit_label,
                    },
                )
                .is_err()
                {
                    log_desktop_event("ERROR", "event=desktop_new_window_failed phase=window");
                }
            } else {
                log_desktop_event("ERROR", "event=desktop_new_window_failed phase=handshake");
            }
        } else {
            log_desktop_event("ERROR", "event=desktop_new_window_failed phase=state");
        }
    });
}

fn desktop_context() -> tauri::Context<tauri::Wry> {
    tauri::generate_context!()
}

fn desktop_opener_plugin<R: tauri::Runtime>() -> impl tauri::plugin::Plugin<R> {
    // WebView navigation owns external links. The plugin's default click hook
    // cancels target="_blank" navigation before our Rust handler sees it.
    tauri_plugin_opener::Builder::new()
        .open_js_links_on_click(false)
        .build()
}

fn start_workspace(
    handle: AppHandle,
    resource_dir: Option<PathBuf>,
    startup_project: Option<PathBuf>,
    app_version: String,
    locale: String,
) {
    let started = match PythonSidecar::spawn(resource_dir.as_deref(), startup_project.as_deref()) {
        Ok(started) => started,
        Err(failure) => {
            show_fatal_startup_error(&handle, &locale, failure);
            return;
        }
    };
    let sidecar = Arc::new(started);
    let dirty = Arc::new(DirtyRegistry::default());
    let reveal = Arc::new(RevealAllowlist::default());
    let recorder = Arc::new(InteractiveRecorder::default());
    if let Some(ref project) = startup_project {
        reveal.allow(project);
    }

    let port = sidecar.port;
    let initial_nonce = sidecar.initial_nonce.as_str().to_string();
    let startup_locale = locale.clone();

    handle.manage(DesktopState {
        sidecar,
        dirty,
        reveal,
        recorder,
        app_version: app_version.clone(),
        locale: locale.clone(),
    });

    let main_handle = handle.clone();
    let scheduled = handle.run_on_main_thread(move || {
        let launch = spawn_desktop_window(
            &main_handle,
            WindowLaunchSpec {
                port,
                nonce: &initial_nonce,
                workspace_url: "/",
                title: "Lixity",
                app_version: &app_version,
                explicit_label: Some("main"),
            },
        );
        match launch {
            Ok(main_window) => {
                if let Some(splash) = main_handle.get_webview_window("splashscreen") {
                    if splash.close().is_err() {
                        log_desktop_event("WARN", "event=desktop_splash_close_failed");
                    }
                }
                if main_window.set_focus().is_err() {
                    log_desktop_event("WARN", "event=desktop_initial_focus_failed");
                }
            }
            Err(_) => {
                show_fatal_startup_error(
                    &main_handle,
                    &startup_locale,
                    StartupFailure::WorkspaceWindow,
                );
            }
        }
    });
    if scheduled.is_err() {
        log_desktop_event("ERROR", "event=desktop_window_scheduling_failed");
        show_fatal_startup_error(&handle, &locale, StartupFailure::WorkspaceWindow);
    }
}

fn handle_run_event(app_handle: &AppHandle, event: RunEvent) {
    match event {
        #[cfg(target_os = "macos")]
        RunEvent::Opened { urls } => {
            let mut queued = false;
            for url in urls {
                if let Ok(path) = url.to_file_path() {
                    if is_openable_project_path(&path) {
                        queue_open_path(app_handle, None, path);
                        queued = true;
                    }
                }
            }
            if queued && app_handle.webview_windows().is_empty() {
                open_fresh_window_async(app_handle.clone(), Some("main"));
            }
        }
        #[cfg(target_os = "macos")]
        RunEvent::Reopen {
            has_visible_windows,
            ..
        } => {
            if !has_visible_windows {
                open_fresh_window_async(app_handle.clone(), Some("main"));
            }
        }
        RunEvent::WindowEvent {
            label,
            event: WindowEvent::Destroyed,
            ..
        } => {
            if app_handle
                .state::<OpenPathRequests>()
                .release_window(&label)
            {
                if let Some(window) = find_target_workspace_window(app_handle, None) {
                    notify_open_paths(&window);
                }
            }
        }
        RunEvent::Exit => {
            if let Some(state) = app_handle.try_state::<DesktopState>() {
                state.recorder.cancel_all();
                state.sidecar.shutdown();
            }
        }
        _ => {}
    }
}

pub fn run() {
    let locale = detect_system_locale();
    let app_version = env!("CARGO_PKG_VERSION").to_string();

    let app = tauri::Builder::default()
        .manage(OpenPathRequests::default())
        .manage(window_chrome::ThemePreference::default())
        .plugin(tauri_plugin_dialog::init())
        .plugin(desktop_opener_plugin())
        .plugin(tauri_plugin_single_instance::init(|app, argv, cwd| {
            if let Some(window) = app.get_webview_window("main") {
                if window.unminimize().is_err() {
                    log_desktop_event("WARN", "event=desktop_restore_failed");
                }
                if window.set_focus().is_err() {
                    log_desktop_event("WARN", "event=desktop_focus_failed");
                }
            }
            if let Some(path) = argv
                .iter()
                .skip(1)
                .map(|argument| Path::new(&cwd).join(argument))
                .find(|p| is_openable_project_path(p))
            {
                queue_open_path(app, None, path);
            }
        }))
        .invoke_handler(tauri::generate_handler![
            take_open_path,
            commands::pick_project_directory,
            commands::pick_import_file,
            commands::save_blob,
            commands::save_export_stream,
            commands::open_project_window,
            commands::open_logs_folder,
            commands::open_external_url,
            commands::reveal_in_file_manager,
            commands::set_dirty_state,
            commands::set_workspace_title,
            commands::get_runtime_environment,
            commands::list_recent_projects,
            commands::record_recent_project,
            commands::remove_recent_project,
            commands::clear_recent_projects,
            commands::get_preferences,
            commands::set_preference,
            commands::check_for_updates,
            commands::audio_capture_list_devices,
            commands::audio_capture_calibrate,
            commands::audio_capture_record_take,
            commands::audio_capture_start_recording,
            commands::audio_capture_status,
            commands::audio_capture_stop_recording,
            commands::audio_capture_cancel_recording,
        ])
        .setup(move |app| {
            window_chrome::set_app_theme(app.handle(), load_preferences().theme.as_deref());
            let app_menu = build_app_menu(app.handle(), &locale)?;
            app.set_menu(app_menu)?;
            #[cfg(target_os = "macos")]
            if !macos_quit::install(app.handle()) {
                log_desktop_event("WARN", "event=desktop_macos_quit_hook_unavailable");
            }

            // Show an instant, zero-IPC frameless splash screen while the local
            // Python 3.12 engine boots on a background thread.
            if WebviewWindowBuilder::new(app, "splashscreen", WebviewUrl::App("splash.html".into()))
                .title("Lixity")
                .inner_size(420.0, 250.0)
                .resizable(false)
                .decorations(false)
                .center()
                .build()
                .is_err()
            {
                log_desktop_event("WARN", "event=desktop_splash_unavailable");
            }

            let handle = app.handle().clone();
            let resource_dir = app.path().resource_dir().ok();
            let startup_project = startup_project_from_args();

            std::thread::spawn(move || {
                start_workspace(handle, resource_dir, startup_project, app_version, locale);
            });

            Ok(())
        })
        .on_menu_event(|app, event| handle_menu_event(app, event.id().as_ref()))
        .on_window_event(handle_window_event)
        .build(desktop_context())
        .expect("error while building Lixity desktop host");

    app.run(handle_run_event);
}

#[cfg(test)]
fn remove_test_directory(path: &Path) {
    if let Err(error) = std::fs::remove_dir_all(path) {
        if error.kind() != std::io::ErrorKind::NotFound && !std::thread::panicking() {
            panic!("test directory cleanup failed: {:?}", error.kind());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn path_notification_retries_once_without_requeueing() {
        let requests = OpenPathRequests::default();
        requests.enqueue(Some("main"), PathBuf::from("sample.md"));
        let mut attempts = 0;
        let result = signal_pending_paths(|| {
            attempts += 1;
            if attempts == 1 {
                return Err("unavailable");
            }
            assert_eq!(requests.take("main"), Some(PathBuf::from("sample.md")));
            Ok(())
        });
        assert_eq!(result, Ok(()));
        assert_eq!(attempts, 2);
        assert_eq!(requests.take("main"), None);

        requests.enqueue(Some("main"), PathBuf::from("pending.md"));
        let mut failures = 0;
        let result = signal_pending_paths(|| {
            failures += 1;
            Err("private path")
        });
        assert_eq!(failures, 2);
        assert_eq!(result, Err("event=desktop_open_path_notification_failed"));
        assert_eq!(requests.take("other"), None);
        assert_eq!(requests.take("main"), Some(PathBuf::from("pending.md")));
    }

    #[test]
    fn desktop_event_failures_do_not_expose_details_or_replay_commands() {
        let mut calls = 0;
        let result = send_desktop_event("test", "private path", |_| {
            calls += 1;
            Err("private URL")
        });
        assert_eq!(calls, 1);
        assert_eq!(result, Err("event=desktop_event_dispatch_failed"));
        let invalid = std::collections::BTreeMap::from([((1, 2), "private path")]);
        let result = send_desktop_event("test", invalid, |_| -> Result<(), ()> {
            panic!("invalid payload reached the WebView")
        });
        assert_eq!(result, Err("event=desktop_event_encoding_failed"));
    }

    #[test]
    fn startup_failures_have_localized_recovery_and_fixed_diagnostics() {
        use std::io::ErrorKind;

        let cases = [
            (StartupFailure::RuntimeMissing, "runtime-files"),
            (StartupFailure::RuntimeClient, "runtime-client"),
            (
                StartupFailure::RuntimeLaunch(ErrorKind::PermissionDenied),
                "runtime-launch kind=PermissionDenied",
            ),
            (StartupFailure::RuntimeReadiness, "runtime-readiness"),
            (StartupFailure::WorkspaceWindow, "workspace-window"),
        ];
        let english = labels_for_locale("en");
        for (failure, phase) in cases {
            assert_eq!(
                failure.diagnostic(),
                format!("event=desktop_startup_failed phase={phase}")
            );
            for locale in ["de-DE", "fr-FR", "es-ES", "it-IT", "pt-PT", "nl-NL"] {
                let labels = labels_for_locale(locale);
                assert!(!failure.message(&labels).is_empty());
                assert_ne!(failure.message(&labels), failure.message(&english));
                assert!(!labels.startup_logs_unavailable.is_empty());
            }
        }
    }

    #[test]
    fn cold_open_paths_wait_for_the_workspace_and_survive_its_redirect() {
        let requests = OpenPathRequests::default();
        requests.enqueue(None, PathBuf::from("Cold launch/lixity.toml"));
        requests.enqueue(None, PathBuf::from("Second manuscript.md"));

        assert_eq!(
            requests.take("main"),
            Some(PathBuf::from("Cold launch/lixity.toml"))
        );
        assert_eq!(
            requests.take("main"),
            Some(PathBuf::from("Second manuscript.md"))
        );
        assert_eq!(requests.take("main"), None);
    }

    #[test]
    fn open_request_uses_the_target_workspace_or_moves_when_it_closes() {
        let requests = OpenPathRequests::default();
        requests.enqueue(Some("project-1"), PathBuf::from("Pending.md"));

        assert_eq!(requests.take("main"), None);
        assert!(requests.release_window("project-1"));
        assert_eq!(requests.take("main"), Some(PathBuf::from("Pending.md")));
        assert!(!requests.release_window("project-1"));
    }

    #[test]
    fn final_window_waits_for_audio_status_and_rechecks_its_own_work() {
        assert_eq!(close_action(false, false, None), CloseAction::CheckAudio);
        assert_eq!(
            close_action(false, false, Some(AudioJobStatus::Idle)),
            CloseAction::Close
        );
        assert_eq!(
            close_action(true, false, Some(AudioJobStatus::Idle)),
            CloseAction::ConfirmWork
        );
        assert_eq!(
            close_action(false, false, Some(AudioJobStatus::Active)),
            CloseAction::ConfirmWork
        );
        assert_eq!(
            close_action(false, false, Some(AudioJobStatus::Unavailable)),
            CloseAction::ConfirmUnavailableAudio
        );
    }

    #[test]
    fn other_workspaces_keep_audio_jobs_running_but_do_not_cover_local_work() {
        assert_eq!(close_action(false, true, None), CloseAction::Close);
        assert_eq!(
            close_action(false, true, Some(AudioJobStatus::Active)),
            CloseAction::Close
        );
        assert_eq!(close_action(true, true, None), CloseAction::ConfirmWork);
    }

    #[test]
    fn app_quit_checks_audio_when_clean_and_guards_local_or_unavailable_work() {
        assert_eq!(quit_action(false, None), QuitAction::CheckAudio);
        assert_eq!(
            quit_action(false, Some(AudioJobStatus::Idle)),
            QuitAction::Quit
        );
        assert_eq!(quit_action(true, None), QuitAction::ConfirmWork);
        assert_eq!(
            quit_action(true, Some(AudioJobStatus::Idle)),
            QuitAction::ConfirmWork
        );
        assert_eq!(
            quit_action(false, Some(AudioJobStatus::Active)),
            QuitAction::ConfirmWork
        );
        assert_eq!(
            quit_action(false, Some(AudioJobStatus::Unavailable)),
            QuitAction::ConfirmUnavailableAudio
        );
    }
}
