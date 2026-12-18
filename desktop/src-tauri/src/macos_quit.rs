//! Intercept macOS `NSApplication` termination (Dock Quit, AppleEvents, logout)
//! so app-level quit always passes through the Rust quit guard.

use std::ffi::{c_char, c_void};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::OnceLock;
use tauri::AppHandle;

const NS_TERMINATE_CANCEL: usize = 0;
const NS_TERMINATE_NOW: usize = 1;

static APP_HANDLE: OnceLock<AppHandle> = OnceLock::new();
static HOOK_INSTALLED: AtomicBool = AtomicBool::new(false);

type ShouldTerminateImp = unsafe extern "C" fn(*mut c_void, *mut c_void, *mut c_void) -> usize;

#[link(name = "objc")]
extern "C" {
    fn objc_getClass(name: *const c_char) -> *mut c_void;
    fn sel_registerName(name: *const c_char) -> *mut c_void;
    fn class_addMethod(
        cls: *mut c_void,
        name: *mut c_void,
        imp: ShouldTerminateImp,
        types: *const c_char,
    ) -> i8;
}

unsafe extern "C" fn application_should_terminate(
    _this: *mut c_void,
    _cmd: *mut c_void,
    _sender: *mut c_void,
) -> usize {
    let reply = std::panic::catch_unwind(|| {
        let Some(app) = APP_HANDLE.get() else {
            return NS_TERMINATE_NOW;
        };
        if crate::should_allow_immediate_macos_terminate(app) {
            return NS_TERMINATE_NOW;
        }
        crate::request_app_quit(app);
        NS_TERMINATE_CANCEL
    });
    reply.unwrap_or(NS_TERMINATE_CANCEL)
}

/// Register `applicationShouldTerminate:` on `tao`'s `TaoAppDelegateParent`.
pub(crate) fn install(app: &AppHandle) -> bool {
    APP_HANDLE.get_or_init(|| app.clone());
    if HOOK_INSTALLED.load(Ordering::Acquire) {
        return true;
    }
    // SAFETY: `objc_getClass`, `sel_registerName`, and `class_addMethod` are
    // standard libobjc runtime functions linked on macOS. All C string literals
    // are static and NUL-terminated. `TaoAppDelegateParent` is registered by
    // `tao` during `EventLoop::new()` before Tauri runs `setup`.
    // `application_should_terminate` matches the 64-bit AppKit signature
    // `-(NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)`
    // (`"Q@:@"`) and catches panics before returning across the C ABI boundary.
    let added = unsafe {
        let cls = objc_getClass(c"TaoAppDelegateParent".as_ptr());
        if cls.is_null() {
            return false;
        }
        let sel = sel_registerName(c"applicationShouldTerminate:".as_ptr());
        if sel.is_null() {
            return false;
        }
        class_addMethod(cls, sel, application_should_terminate, c"Q@:@".as_ptr()) != 0
    };
    if added {
        HOOK_INSTALLED.store(true, Ordering::Release);
    }
    added
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn objective_c_terminate_selector_resolves() {
        // SAFETY: `sel_registerName` is a pure libobjc lookup with a static C string.
        let sel = unsafe { sel_registerName(c"applicationShouldTerminate:".as_ptr()) };
        assert!(!sel.is_null());
    }
}
