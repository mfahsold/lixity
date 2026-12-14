//! Native workspace title and appearance.

use crate::sidecar::log_desktop_event;
use std::sync::{LazyLock, Mutex};
use tauri::{window::Color, AppHandle, Manager, Theme, WebviewWindow};

const PRODUCT: &str = "Lixity";

pub(crate) fn workspace_title(project: &str) -> String {
    let title = project
        .chars()
        .map(|character| {
            if character.is_control() {
                ' '
            } else {
                character
            }
        })
        .collect::<String>();
    let title: String = title.trim().chars().take(120).collect();
    if title.is_empty() || title == PRODUCT {
        PRODUCT.to_owned()
    } else {
        format!("{title} — {PRODUCT}")
    }
}

#[cfg(target_os = "macos")]
pub(crate) fn native_title_bar<'a, R: tauri::Runtime, M: tauri::Manager<R>>(
    builder: tauri::WebviewWindowBuilder<'a, R, M>,
) -> tauri::WebviewWindowBuilder<'a, R, M> {
    builder.title_bar_style(tauri::TitleBarStyle::Transparent)
}

#[derive(Default)]
pub(crate) struct ThemePreference(Mutex<Option<Theme>>);

impl ThemePreference {
    fn set(&self, theme: Option<&str>) -> Option<Theme> {
        let preference = match theme {
            Some("light") => Some(Theme::Light),
            Some("dark") => Some(Theme::Dark),
            _ => None,
        };
        *self.0.lock().unwrap() = preference;
        preference
    }

    fn resolve(&self, system: impl FnOnce() -> Option<Theme>) -> Option<Theme> {
        // A system notification can arrive after the author chose an override.
        // Release the lock before asking the native window for its appearance.
        let preference = *self.0.lock().unwrap();
        preference.or_else(system)
    }
}

pub(crate) fn set_app_theme(app: &AppHandle, theme: Option<&str>) {
    let preference = app.state::<ThemePreference>().set(theme);
    app.set_theme(preference);
}

fn backdrop(theme: Theme) -> Option<Color> {
    static DARK: LazyLock<Option<Color>> =
        LazyLock::new(|| super::design_tokens::value("--bg-dark")?.parse().ok());
    static LIGHT: LazyLock<Option<Color>> =
        LazyLock::new(|| super::design_tokens::value("--bg-light")?.parse().ok());
    if theme == Theme::Dark {
        *DARK
    } else {
        *LIGHT
    }
}

pub(crate) fn apply_backdrop(window: &WebviewWindow, notification: Option<Theme>) {
    let theme = window
        .state::<ThemePreference>()
        .resolve(|| notification.or_else(|| window.theme().ok()));
    let Some(color) = theme.and_then(backdrop) else {
        log_desktop_event("WARN", "event=desktop_background_unavailable");
        return;
    };
    // Tauri colors both layers where supported. On macOS the native title bar
    // uses this color and the WKWebView document uses the same CSS tokens.
    if window.set_background_color(Some(color)).is_err() {
        log_desktop_event("WARN", "event=desktop_background_update_failed");
    }
}

pub(crate) fn apply_zoom(window: &WebviewWindow, zoom: f64) {
    if window.set_zoom(zoom).is_err() {
        log_desktop_event("WARN", "event=desktop_zoom_update_failed");
    }
}

pub(crate) fn zoom_workspaces(app: &AppHandle, zoom: f64) {
    for window in app.webview_windows().values() {
        if window.label() != "splashscreen" {
            apply_zoom(window, zoom);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn theme_overrides_ignore_late_notifications_until_reset_to_automatic() {
        let setting = ThemePreference::default();
        assert_eq!(setting.resolve(|| Some(Theme::Dark)), Some(Theme::Dark));
        assert_eq!(setting.set(Some("light")), Some(Theme::Light));
        assert_eq!(setting.resolve(|| Some(Theme::Dark)), Some(Theme::Light));
        assert_eq!(setting.set(Some("dark")), Some(Theme::Dark));
        assert_eq!(
            setting.resolve(|| panic!("no native query")),
            Some(Theme::Dark)
        );
        assert_eq!(setting.set(None), None);
        assert_eq!(setting.resolve(|| Some(Theme::Light)), Some(Theme::Light));
        assert_eq!(setting.resolve(|| Some(Theme::Dark)), Some(Theme::Dark));
        assert_eq!(setting.resolve(|| None), None);
    }

    #[test]
    fn titles_use_the_same_rules_for_new_and_reused_windows() {
        assert_eq!(workspace_title(" \n Lixity \t"), "Lixity");
        assert_eq!(
            workspace_title("  Über den Berg  "),
            "Über den Berg — Lixity"
        );
        assert_eq!(workspace_title("\0\r\t"), "Lixity");
        assert_eq!(
            workspace_title(&"é".repeat(140)),
            format!("{} — Lixity", "é".repeat(120))
        );
    }

    #[test]
    fn backdrop_uses_opaque_workspace_tokens() {
        let light = backdrop(Theme::Light).expect("light background token");
        let dark = backdrop(Theme::Dark).expect("dark background token");
        assert_ne!(light, dark);
        assert_eq!(light.3, 255);
        assert_eq!(dark.3, 255);
    }
}
