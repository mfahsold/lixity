//! Local window geometry persistence (never stores manuscript text or project paths).

use crate::desktop_state::StateFile;
use serde::{Deserialize, Serialize};

static GEOMETRY: StateFile = StateFile::new("window-state.json", "window geometry");

pub const DEFAULT_WIDTH: f64 = 1340.0;
pub const DEFAULT_HEIGHT: f64 = 880.0;
pub const MIN_WIDTH: f64 = 760.0;
pub const MIN_HEIGHT: f64 = 560.0;
const MAX_WIDTH: f64 = 3840.0;
const MAX_HEIGHT: f64 = 2160.0;
const MAX_COORD: f64 = 10_000.0;
const TITLE_BAR_HEIGHT: f64 = 32.0;
const MIN_VISIBLE_TITLE_WIDTH: f64 = 96.0;
const MIN_VISIBLE_TITLE_HEIGHT: f64 = 16.0;

pub(crate) struct WorkArea {
    pub(crate) x: f64,
    pub(crate) y: f64,
    pub(crate) width: f64,
    pub(crate) height: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct WindowGeometry {
    #[serde(default = "default_schema")]
    pub schema_version: String,
    pub width: f64,
    pub height: f64,
    pub x: Option<f64>,
    pub y: Option<f64>,
    #[serde(default)]
    pub maximized: bool,
}

fn default_schema() -> String {
    "lixity-desktop-window-state/1".to_string()
}

impl Default for WindowGeometry {
    fn default() -> Self {
        Self {
            schema_version: default_schema(),
            width: DEFAULT_WIDTH,
            height: DEFAULT_HEIGHT,
            x: None,
            y: None,
            maximized: false,
        }
    }
}

impl WindowGeometry {
    pub fn sanitized(mut self) -> Self {
        self.schema_version = default_schema();
        self.width = if self.width.is_finite() {
            self.width.clamp(MIN_WIDTH, MAX_WIDTH)
        } else {
            DEFAULT_WIDTH
        };
        self.height = if self.height.is_finite() {
            self.height.clamp(MIN_HEIGHT, MAX_HEIGHT)
        } else {
            DEFAULT_HEIGHT
        };
        let valid_coord = |v: f64| v.is_finite() && (-MAX_COORD..=MAX_COORD).contains(&v);
        match (self.x, self.y) {
            (Some(x), Some(y)) if valid_coord(x) && valid_coord(y) => {}
            _ => {
                self.x = None;
                self.y = None;
            }
        }
        self
    }

    pub(crate) fn should_recenter(&self, work_areas: impl IntoIterator<Item = WorkArea>) -> bool {
        let (Some(x), Some(y)) = (self.x, self.y) else {
            return false;
        };
        let mut work_areas = work_areas.into_iter().peekable();
        // A missing monitor inventory cannot establish that the saved window is off-screen.
        work_areas.peek().is_some()
            && !work_areas.any(|area| {
                let width = (x + self.width).min(area.x + area.width) - x.max(area.x);
                let height = (y + TITLE_BAR_HEIGHT).min(area.y + area.height) - y.max(area.y);
                width >= MIN_VISIBLE_TITLE_WIDTH && height >= MIN_VISIBLE_TITLE_HEIGHT
            })
    }
}

pub fn load_window_geometry() -> WindowGeometry {
    GEOMETRY.read::<WindowGeometry>().sanitized()
}

pub fn save_window_geometry(geometry: WindowGeometry) {
    if GEOMETRY.write(&geometry.sanitized()).is_err() {
        crate::log_desktop_event("WARN", "event=desktop_geometry_save_failed");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn primary_work_area() -> WorkArea {
        WorkArea {
            x: 0.0,
            y: 33.0,
            width: 1728.0,
            height: 994.0,
        }
    }

    fn saved_position(x: f64, y: f64) -> WindowGeometry {
        WindowGeometry {
            x: Some(x),
            y: Some(y),
            ..WindowGeometry::default()
        }
    }

    #[test]
    fn clamps_extreme_dimensions_and_invalid_coords() {
        let raw = WindowGeometry {
            schema_version: String::new(),
            width: 120.0,
            height: 99_999.0,
            x: Some(f64::NAN),
            y: Some(100.0),
            maximized: false,
        };
        let clean = raw.sanitized();
        assert_eq!(clean.width, MIN_WIDTH);
        assert_eq!(clean.height, MAX_HEIGHT);
        assert_eq!(clean.x, None);
        assert_eq!(clean.y, None);
        assert_eq!(clean.schema_version, "lixity-desktop-window-state/1");
    }

    #[test]
    fn preserves_valid_window_geometry_roundtrip() {
        let original = WindowGeometry {
            schema_version: default_schema(),
            width: 1440.0,
            height: 920.0,
            x: Some(80.0),
            y: Some(60.0),
            maximized: true,
        };
        let json = serde_json::to_string(&original).unwrap();
        let parsed: WindowGeometry = serde_json::from_str(&json).unwrap();
        assert_eq!(parsed.sanitized(), original);
    }

    #[test]
    fn recenters_a_detached_window_or_one_with_a_hidden_title_bar() {
        assert!(saved_position(3000.0, 100.0).should_recenter([primary_work_area()]));
        assert!(saved_position(100.0, -200.0).should_recenter([primary_work_area()]));
        assert!(saved_position(1720.0, 100.0).should_recenter([primary_work_area()]));
    }

    #[test]
    fn keeps_reachable_windows_on_negative_coordinates_or_partially_in_view() {
        let left = WorkArea {
            x: -1440.0,
            y: -100.0,
            width: 1440.0,
            height: 900.0,
        };
        assert!(!saved_position(-1200.0, -80.0).should_recenter([primary_work_area(), left]));
        assert!(!saved_position(1500.0, 24.0).should_recenter([primary_work_area()]));
    }

    #[test]
    fn leaves_placement_alone_without_saved_coordinates_or_a_monitor_inventory() {
        assert!(!WindowGeometry::default().should_recenter([primary_work_area()]));
        assert!(!saved_position(3000.0, 100.0).should_recenter([]));
    }
}
