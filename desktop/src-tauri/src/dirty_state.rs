//! Per-window dirty sources, window-close guard, and app-quit guard state.

use std::collections::hash_map::Entry;
use std::collections::HashMap;
use std::sync::{Arc, Mutex};

/// Identity of one close attempt, independent of a reusable window label.
#[derive(Clone)]
pub(crate) struct CloseAttempt(Arc<()>);

/// Identity of one app-wide quit attempt.
#[derive(Clone)]
pub(crate) struct QuitAttempt(Arc<()>);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DirtySource {
    Editor,
    Research,
    VoiceReview,
    UnsavedTake,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct WindowDirtyFlags {
    pub editor: bool,
    pub research: bool,
    pub voice_review: bool,
    pub unsaved_take: bool,
}

impl WindowDirtyFlags {
    pub fn any(self) -> bool {
        self.editor || self.research || self.voice_review || self.unsaved_take
    }

    fn set(&mut self, source: DirtySource, dirty: bool) {
        match source {
            DirtySource::Editor => self.editor = dirty,
            DirtySource::Research => self.research = dirty,
            DirtySource::VoiceReview => self.voice_review = dirty,
            DirtySource::UnsavedTake => self.unsaved_take = dirty,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum AudioJobStatus {
    Idle,
    Active,
    Unavailable,
}

pub(crate) enum CloseRequest {
    Evaluate(CloseAttempt, Option<AudioJobStatus>),
    Authorized,
    KeepOpen,
}

pub(crate) enum QuitRequest {
    Start(QuitAttempt),
    Busy,
}

#[derive(Clone, Copy)]
enum CloseDecision {
    Pending,
    AudioChecked(AudioJobStatus),
    Confirmed,
    Closing,
}

struct WindowCloseRequest {
    attempt: CloseAttempt,
    decision: CloseDecision,
}

enum QuitPhase {
    Pending(QuitAttempt),
    Quitting,
}

#[derive(Default)]
struct GuardState {
    close_requests: HashMap<String, WindowCloseRequest>,
    quit: Option<QuitPhase>,
}

#[derive(Default)]
pub struct DirtyRegistry {
    windows: Mutex<HashMap<String, WindowDirtyFlags>>,
    guards: Mutex<GuardState>,
}

impl DirtyRegistry {
    pub fn set_dirty(&self, window_label: &str, source: DirtySource, dirty: bool) {
        if let Ok(mut map) = self.windows.lock() {
            let entry = map.entry(window_label.to_string()).or_default();
            entry.set(source, dirty);
            if !entry.any() {
                map.remove(window_label);
            }
        }
    }

    pub fn set_editor_dirty(&self, window_label: &str, dirty: bool) {
        self.set_dirty(window_label, DirtySource::Editor, dirty);
    }

    pub fn clear_window_dirty(&self, window_label: &str) {
        if let Ok(mut map) = self.windows.lock() {
            map.remove(window_label);
        }
    }

    pub(crate) fn request_close(&self, window_label: &str) -> CloseRequest {
        let Ok(mut state) = self.guards.lock() else {
            return CloseRequest::KeepOpen;
        };
        match state.quit {
            Some(QuitPhase::Pending(_)) => return CloseRequest::KeepOpen,
            Some(QuitPhase::Quitting) => return CloseRequest::Authorized,
            None => {}
        }
        match state.close_requests.entry(window_label.to_string()) {
            Entry::Vacant(entry) => {
                let attempt = CloseAttempt(Arc::new(()));
                entry.insert(WindowCloseRequest {
                    attempt: attempt.clone(),
                    decision: CloseDecision::Pending,
                });
                CloseRequest::Evaluate(attempt, None)
            }
            Entry::Occupied(mut entry) => {
                let request = entry.get_mut();
                match request.decision {
                    CloseDecision::Pending | CloseDecision::Closing => CloseRequest::KeepOpen,
                    CloseDecision::AudioChecked(status) => {
                        request.decision = CloseDecision::Pending;
                        CloseRequest::Evaluate(request.attempt.clone(), Some(status))
                    }
                    CloseDecision::Confirmed => {
                        request.decision = CloseDecision::Closing;
                        CloseRequest::Authorized
                    }
                }
            }
        }
    }

    pub(crate) fn audio_checked(
        &self,
        window_label: &str,
        attempt: &CloseAttempt,
        status: AudioJobStatus,
    ) -> bool {
        self.resolve_pending(window_label, attempt, CloseDecision::AudioChecked(status))
    }

    pub(crate) fn confirm_close(&self, window_label: &str, attempt: &CloseAttempt) -> bool {
        self.resolve_pending(window_label, attempt, CloseDecision::Confirmed)
    }

    pub(crate) fn commit_close(&self, window_label: &str, attempt: &CloseAttempt) -> bool {
        self.resolve_pending(window_label, attempt, CloseDecision::Closing)
    }

    fn resolve_pending(
        &self,
        window_label: &str,
        attempt: &CloseAttempt,
        decision: CloseDecision,
    ) -> bool {
        let Ok(mut state) = self.guards.lock() else {
            return false;
        };
        let Some(request) = state.close_requests.get_mut(window_label) else {
            return false;
        };
        if !Arc::ptr_eq(&request.attempt.0, &attempt.0)
            || !matches!(request.decision, CloseDecision::Pending)
        {
            return false;
        }
        request.decision = decision;
        true
    }

    pub(crate) fn cancel_close(&self, window_label: &str, attempt: &CloseAttempt) {
        if let Ok(mut state) = self.guards.lock() {
            if state
                .close_requests
                .get(window_label)
                .is_some_and(|request| {
                    Arc::ptr_eq(&request.attempt.0, &attempt.0)
                        && !matches!(request.decision, CloseDecision::Closing)
                })
            {
                state.close_requests.remove(window_label);
            }
        }
    }

    pub(crate) fn is_closing(&self, window_label: &str) -> bool {
        self.guards.lock().is_ok_and(|state| {
            state
                .close_requests
                .get(window_label)
                .is_some_and(|request| {
                    matches!(
                        request.decision,
                        CloseDecision::Confirmed | CloseDecision::Closing
                    )
                })
        })
    }

    pub(crate) fn begin_quit(&self) -> QuitRequest {
        let Ok(mut state) = self.guards.lock() else {
            return QuitRequest::Busy;
        };
        let pending_window_close = state
            .close_requests
            .values()
            .any(|request| !matches!(request.decision, CloseDecision::Closing));
        if state.quit.is_some() || pending_window_close {
            return QuitRequest::Busy;
        }
        let attempt = QuitAttempt(Arc::new(()));
        state.quit = Some(QuitPhase::Pending(attempt.clone()));
        QuitRequest::Start(attempt)
    }

    pub(crate) fn is_quit_pending(&self, attempt: &QuitAttempt) -> bool {
        self.guards.lock().is_ok_and(|state| {
            matches!(&state.quit, Some(QuitPhase::Pending(current)) if Arc::ptr_eq(&current.0, &attempt.0))
        })
    }

    pub(crate) fn commit_quit(&self, attempt: &QuitAttempt) -> bool {
        let Ok(mut state) = self.guards.lock() else {
            return false;
        };
        if matches!(&state.quit, Some(QuitPhase::Pending(current)) if Arc::ptr_eq(&current.0, &attempt.0))
        {
            state.quit = Some(QuitPhase::Quitting);
            return true;
        }
        false
    }

    pub(crate) fn cancel_quit(&self, attempt: &QuitAttempt) {
        if let Ok(mut state) = self.guards.lock() {
            if matches!(&state.quit, Some(QuitPhase::Pending(current)) if Arc::ptr_eq(&current.0, &attempt.0))
            {
                state.quit = None;
            }
        }
    }

    pub(crate) fn is_quitting(&self) -> bool {
        self.guards
            .lock()
            .is_ok_and(|state| matches!(state.quit, Some(QuitPhase::Quitting)))
    }

    pub fn remove_window(&self, window_label: &str) {
        self.clear_window_dirty(window_label);
        if let Ok(mut state) = self.guards.lock() {
            state.close_requests.remove(window_label);
        }
    }

    pub fn window_dirty_flags(&self, window_label: &str) -> WindowDirtyFlags {
        self.windows
            .lock()
            .ok()
            .and_then(|map| map.get(window_label).copied())
            .unwrap_or_default()
    }

    pub fn is_window_dirty(&self, window_label: &str) -> bool {
        self.window_dirty_flags(window_label).any()
    }

    pub fn any_dirty(&self) -> bool {
        self.windows
            .lock()
            .ok()
            .map(|map| map.values().any(|flags| flags.any()))
            .unwrap_or(false)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn request(reg: &DirtyRegistry, label: &str) -> CloseAttempt {
        let CloseRequest::Evaluate(attempt, None) = reg.request_close(label) else {
            panic!("expected a new close attempt");
        };
        attempt
    }

    #[test]
    fn tracks_dirty_windows_and_one_shot_force_close() {
        let reg = DirtyRegistry::default();
        assert!(!reg.any_dirty());
        reg.set_editor_dirty("main", true);
        assert!(reg.is_window_dirty("main"));
        assert!(reg.any_dirty());

        let first = request(&reg, "main");
        assert!(matches!(reg.request_close("main"), CloseRequest::KeepOpen));
        assert!(!reg.is_closing("main"));
        reg.cancel_close("main", &first);

        let retry = request(&reg, "main");
        assert!(reg.confirm_close("main", &retry));
        assert!(reg.is_closing("main"));
        assert!(matches!(
            reg.request_close("main"),
            CloseRequest::Authorized
        ));
        assert!(matches!(reg.request_close("main"), CloseRequest::KeepOpen));

        reg.remove_window("main");
        assert!(!reg.is_window_dirty("main"));
        assert!(!reg.any_dirty());
    }

    #[test]
    fn dirty_sources_stay_independent_and_clear_on_navigation() {
        let reg = DirtyRegistry::default();
        reg.set_dirty("main", DirtySource::Editor, true);
        reg.set_dirty("main", DirtySource::Research, true);
        reg.set_dirty("main", DirtySource::VoiceReview, true);
        reg.set_dirty("main", DirtySource::UnsavedTake, true);
        assert_eq!(
            reg.window_dirty_flags("main"),
            WindowDirtyFlags {
                editor: true,
                research: true,
                voice_review: true,
                unsaved_take: true,
            }
        );

        reg.set_editor_dirty("main", false);
        assert!(reg.is_window_dirty("main"));
        assert_eq!(
            reg.window_dirty_flags("main"),
            WindowDirtyFlags {
                editor: false,
                research: true,
                voice_review: true,
                unsaved_take: true,
            }
        );

        reg.set_dirty("main", DirtySource::Research, false);
        reg.set_dirty("main", DirtySource::UnsavedTake, false);
        assert!(reg.is_window_dirty("main"));
        assert!(reg.any_dirty());
        reg.set_dirty("main", DirtySource::VoiceReview, false);
        assert!(!reg.any_dirty());
        reg.set_dirty("main", DirtySource::VoiceReview, true);

        reg.clear_window_dirty("main");
        assert!(!reg.is_window_dirty("main"));
        assert!(!reg.any_dirty());
    }

    #[test]
    fn quit_guard_blocks_reentrancy_and_preserves_state_on_cancel() {
        let reg = DirtyRegistry::default();
        reg.set_dirty("main", DirtySource::Research, true);

        let QuitRequest::Start(first) = reg.begin_quit() else {
            panic!("expected quit attempt");
        };
        assert!(reg.is_quit_pending(&first));
        assert!(matches!(reg.begin_quit(), QuitRequest::Busy));
        assert!(matches!(reg.request_close("main"), CloseRequest::KeepOpen));
        assert!(!reg.is_quitting());

        reg.cancel_quit(&first);
        assert!(!reg.is_quit_pending(&first));
        assert!(reg.any_dirty());

        let QuitRequest::Start(retry) = reg.begin_quit() else {
            panic!("expected quit retry after cancel");
        };
        assert!(!reg.commit_quit(&first));
        assert!(reg.commit_quit(&retry));
        assert!(reg.is_quitting());
        reg.cancel_quit(&retry);
        assert!(reg.is_quitting());
        assert!(matches!(reg.begin_quit(), QuitRequest::Busy));
        assert!(matches!(
            reg.request_close("main"),
            CloseRequest::Authorized
        ));
    }

    #[test]
    fn pending_window_close_defers_quit_until_resolved() {
        let reg = DirtyRegistry::default();
        let attempt = request(&reg, "main");
        assert!(matches!(reg.begin_quit(), QuitRequest::Busy));
        reg.cancel_close("main", &attempt);
        assert!(matches!(reg.begin_quit(), QuitRequest::Start(_)));
    }

    #[test]
    fn resumed_audio_check_carries_its_result_once() {
        let reg = DirtyRegistry::default();
        let attempt = request(&reg, "main");
        assert!(matches!(reg.request_close("main"), CloseRequest::KeepOpen));
        assert!(reg.audio_checked("main", &attempt, AudioJobStatus::Unavailable));

        let CloseRequest::Evaluate(resumed, Some(AudioJobStatus::Unavailable)) =
            reg.request_close("main")
        else {
            panic!("expected the unavailable audio status");
        };
        assert!(matches!(reg.request_close("main"), CloseRequest::KeepOpen));
        reg.cancel_close("main", &resumed);
        request(&reg, "main");
    }

    #[test]
    fn old_callbacks_cannot_resolve_or_cancel_a_reopened_window() {
        let reg = DirtyRegistry::default();
        let old = request(&reg, "main");
        assert!(reg.commit_close("main", &old));
        assert!(reg.is_closing("main"));
        assert!(!reg.is_closing("project-1"));
        reg.remove_window("main");

        let fresh = request(&reg, "main");
        reg.cancel_close("main", &old);
        assert!(!reg.audio_checked("main", &old, AudioJobStatus::Idle));
        assert!(!reg.confirm_close("main", &old));
        assert!(reg.confirm_close("main", &fresh));
    }
}
