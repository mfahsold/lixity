//! Local desktop JSON persistence shared by workspace windows.

use crate::security::random_token_hex;
use serde::{de::DeserializeOwned, Serialize};
use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard};

/// Keep the original write failure while reporting unexpected staging leftovers.
pub(crate) fn remove_failed_stage(path: &Path) {
    if let Err(error) = fs::remove_file(path) {
        if error.kind() != std::io::ErrorKind::NotFound {
            crate::log_desktop_event("WARN", "event=desktop_staging_cleanup_failed");
        }
    }
}

pub(crate) struct StateFile {
    name: &'static str,
    label: &'static str,
    mutation: Mutex<()>,
}

impl StateFile {
    pub(crate) const fn new(name: &'static str, label: &'static str) -> Self {
        Self {
            name,
            label,
            mutation: Mutex::new(()),
        }
    }

    pub(crate) fn read<T: Default + DeserializeOwned>(&self) -> T {
        self.path()
            .map(|path| Self::read_at(&path))
            .unwrap_or_default()
    }

    pub(crate) fn update<T: Default + DeserializeOwned + Serialize>(
        &self,
        apply: impl FnOnce(T) -> Result<T, String>,
    ) -> Result<T, String> {
        self.update_at(&self.path()?, apply)
    }

    pub(crate) fn write<T: Serialize>(&self, value: &T) -> Result<(), String> {
        let path = self.path()?;
        let _mutation = self.lock()?;
        self.write_at(&path, value, None)
    }

    fn path(&self) -> Result<PathBuf, String> {
        let base = dirs::data_local_dir()
            .or_else(dirs::config_dir)
            .ok_or_else(|| "Unable to resolve local application state directory".to_string())?;
        let dir = base.join("lixity").join("desktop");
        fs::create_dir_all(&dir).map_err(|e| format!("Failed creating desktop state dir: {e}"))?;
        Ok(dir.join(self.name))
    }

    fn lock(&self) -> Result<MutexGuard<'_, ()>, String> {
        self.mutation
            .lock()
            .map_err(|_| format!("Another {} update failed", self.label))
    }

    fn read_at<T: Default + DeserializeOwned>(path: &Path) -> T {
        fs::read(path)
            .ok()
            .and_then(|raw| serde_json::from_slice(&raw).ok())
            .unwrap_or_default()
    }

    fn update_at<T: Default + DeserializeOwned + Serialize>(
        &self,
        path: &Path,
        apply: impl FnOnce(T) -> Result<T, String>,
    ) -> Result<T, String> {
        let _mutation = self.lock()?;
        let previous = match fs::read(path) {
            Ok(bytes) => Some(bytes),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => None,
            Err(error) => return Err(format!("Failed reading {}: {error}", self.label)),
        };
        let current = previous
            .as_deref()
            .and_then(|bytes| serde_json::from_slice(bytes).ok())
            .unwrap_or_default();
        let next = apply(current)?;
        self.write_at(path, &next, previous.as_deref())?;
        Ok(next)
    }

    fn write_at<T: Serialize>(
        &self,
        path: &Path,
        value: &T,
        previous: Option<&[u8]>,
    ) -> Result<(), String> {
        let json = serde_json::to_vec_pretty(value).map_err(|e| e.to_string())?;
        // Only skip a replacement when the bytes on disk already match. Missing
        // or damaged state must still be repaired even for a default setting.
        if previous == Some(json.as_slice()) {
            return Ok(());
        }
        let stage = path.with_file_name(format!(
            ".lixity-state-{}.part",
            random_token_hex().as_str()
        ));
        let mut file = File::options()
            .write(true)
            .create_new(true)
            .open(&stage)
            .map_err(|e| format!("Failed staging {}: {e}", self.label))?;
        let written = file.write_all(&json).and_then(|_| file.sync_all());
        drop(file);
        let result = written
            .map_err(|e| format!("Failed writing {}: {e}", self.label))
            .and_then(|()| {
                fs::rename(&stage, path)
                    .map_err(|e| format!("Failed replacing {}: {e}", self.label))
            });
        if result.is_err() {
            remove_failed_stage(&stage);
        }
        result
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Barrier;
    use std::thread;

    struct Fixture(PathBuf);

    impl Fixture {
        fn new() -> Self {
            let path = std::env::temp_dir().join(format!(
                "lixity-desktop-state-test-{}",
                random_token_hex().as_str()
            ));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            crate::remove_test_directory(&self.0);
        }
    }

    #[test]
    fn parallel_updates_keep_every_change() {
        let fixture = Fixture::new();
        let state = StateFile::new("state.json", "synthetic state");
        let path = fixture.0.join(state.name);
        let participants: usize = 8;
        let ready = Barrier::new(participants);

        thread::scope(|scope| {
            for entry in 0..participants {
                let (state, path, ready) = (&state, &path, &ready);
                scope.spawn(move || {
                    ready.wait();
                    state
                        .update_at(path, |mut entries: Vec<usize>| {
                            entries.push(entry);
                            Ok(entries)
                        })
                        .unwrap();
                });
            }
        });

        let mut entries: Vec<usize> = StateFile::read_at(&path);
        entries.sort_unstable();
        assert_eq!(entries, (0..participants).collect::<Vec<_>>());
        assert_eq!(fs::read_dir(&fixture.0).unwrap().count(), 1);
    }

    #[test]
    fn unchanged_settings_keep_the_existing_file_but_defaults_repair_bad_state() {
        use crate::preferences::{step_zoom, DesktopPreferences, MAX_ZOOM, ZOOM_STEP};
        use std::time::{Duration, UNIX_EPOCH};

        let fixture = Fixture::new();
        let state = StateFile::new("preferences.json", "synthetic preferences");
        let path = fixture.0.join(state.name);
        fs::write(&path, b"{").unwrap();
        state.update_at::<DesktopPreferences>(&path, Ok).unwrap();
        let repaired: DesktopPreferences =
            serde_json::from_slice(&fs::read(&path).unwrap()).unwrap();
        assert_eq!(repaired, DesktopPreferences::default());

        state
            .update_at(&path, |mut preferences: DesktopPreferences| {
                preferences.zoom = MAX_ZOOM;
                Ok(preferences)
            })
            .unwrap();
        File::options()
            .write(true)
            .open(&path)
            .unwrap()
            .set_modified(UNIX_EPOCH + Duration::from_secs(1_000_000_000))
            .unwrap();
        let modified = fs::metadata(&path).unwrap().modified().unwrap();
        let result = state
            .update_at(&path, |mut preferences: DesktopPreferences| {
                preferences.zoom = step_zoom(preferences.zoom, ZOOM_STEP);
                Ok(preferences)
            })
            .unwrap();
        assert_eq!(result.zoom, MAX_ZOOM);
        assert_eq!(fs::metadata(&path).unwrap().modified().unwrap(), modified);
    }

    #[test]
    fn unreadable_state_is_not_treated_as_an_empty_store_during_updates() {
        let fixture = Fixture::new();
        let state = StateFile::new("state.json", "synthetic state");
        let path = fixture.0.join(state.name);
        fs::create_dir(&path).unwrap();
        let error = state
            .update_at::<u32>(&path, |_| panic!("cannot update unreadable state"))
            .unwrap_err();
        assert!(error.starts_with("Failed reading synthetic state"));
    }

    #[test]
    fn interrupted_staging_preserves_last_committed_state() {
        let fixture = Fixture::new();
        let state = StateFile::new("state.json", "synthetic state");
        let path = fixture.0.join(state.name);
        let stale = fixture.0.join(".lixity-state-interrupted.part");
        state.write_at(&path, &1_u32, None).unwrap();
        fs::write(&stale, b"{").unwrap();

        let value = state.update_at(&path, |value: u32| Ok(value + 1)).unwrap();

        assert_eq!(value, 2);
        assert_eq!(StateFile::read_at::<u32>(&path), 2);
        assert_eq!(fs::read(&stale).unwrap(), b"{");
    }

    #[test]
    fn failed_replacement_leaves_destination_and_removes_staging_file() {
        let fixture = Fixture::new();
        let state = StateFile::new("state.json", "synthetic state");
        let path = fixture.0.join(state.name);
        fs::create_dir(&path).unwrap();
        let original = path.join("retained");
        fs::write(&original, b"keep").unwrap();

        assert!(state.write_at(&path, &1_u32, None).is_err());
        assert_eq!(fs::read(original).unwrap(), b"keep");
        assert_eq!(fs::read_dir(&fixture.0).unwrap().count(), 1);
    }
}
