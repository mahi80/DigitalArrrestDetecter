//! # dad_core - Digital Arrest Detector core
//!
//! Tiny, dependency-light Rust library that ships inside the Android and iOS apps:
//!
//! * [`engine::CallSession`] - streaming analysis of call/chat text (English, Hindi, Hinglish)
//! * [`upi_guard::check_payment`] - context-based payment guard (works without call audio)
//!
//! Build with `--features ffi` to expose a UniFFI API ([`Detector`], [`DetectorSession`],
//! [`check_payment_ffi`]) for Kotlin and Swift.

pub mod classifier;
pub mod engine;
pub mod rules;
pub mod upi_guard;

use std::sync::{Arc, LazyLock};

pub use classifier::Classifier;
pub use engine::{Assessment, CallSession, RiskLevel, SignalHit, StageFlag, normalize};
pub use rules::{Rules, RulesError};
pub use upi_guard::{Decision, GuardResult, PaymentContext, check_payment};

static EMBEDDED: LazyLock<Arc<Rules>> = LazyLock::new(|| Arc::new(Rules::embedded()));
static EMBEDDED_CLF: LazyLock<Arc<Classifier>> = LazyLock::new(|| Arc::new(Classifier::embedded()));

/// Rules compiled into the binary.
pub fn embedded_rules() -> Arc<Rules> {
    EMBEDDED.clone()
}

/// Classifier compiled into the binary (~256 KB of int8 weights once loaded).
pub fn embedded_classifier() -> Arc<Classifier> {
    EMBEDDED_CLF.clone()
}

/// New session with the embedded rules and classifier.
pub fn new_session() -> CallSession {
    CallSession::new(embedded_rules()).with_classifier(Some(embedded_classifier()))
}

/// One-shot analysis of a full transcript with the embedded rules and classifier.
pub fn analyze(text: &str) -> Assessment {
    new_session().feed(text)
}

// ---------------------------------------------------------------------------------- FFI
#[cfg(feature = "ffi")]
uniffi::setup_scaffolding!();

#[cfg(feature = "ffi")]
mod ffi {
    use std::sync::{Arc, Mutex};

    use super::*;

    #[derive(Debug, uniffi::Error)]
    pub enum DetectorError {
        InvalidRules { reason: String },
    }

    impl std::fmt::Display for DetectorError {
        fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            match self {
                DetectorError::InvalidRules { reason } => write!(f, "invalid rules: {reason}"),
            }
        }
    }

    impl std::error::Error for DetectorError {}

    /// Holds compiled rules. Create once per app; share across sessions.
    #[derive(uniffi::Object)]
    pub struct Detector {
        rules: Arc<Rules>,
    }

    #[uniffi::export]
    impl Detector {
        /// Detector using the rules compiled into the library.
        #[uniffi::constructor]
        pub fn new() -> Arc<Self> {
            Arc::new(Self { rules: embedded_rules() })
        }

        /// Detector using a newer rules file downloaded at runtime (no app update needed).
        #[uniffi::constructor]
        pub fn from_rules_json(json: String) -> Result<Arc<Self>, DetectorError> {
            Rules::from_json(&json)
                .map(|r| Arc::new(Self { rules: Arc::new(r) }))
                .map_err(|e| DetectorError::InvalidRules { reason: e.to_string() })
        }

        pub fn rules_version(&self) -> String {
            self.rules.version.clone()
        }

        /// Start analysing a new call or chat thread.
        pub fn new_session(&self) -> Arc<DetectorSession> {
            Arc::new(DetectorSession {
                inner: Mutex::new(
                    CallSession::new(self.rules.clone()).with_classifier(Some(embedded_classifier())),
                ),
            })
        }

        pub fn analyze(&self, text: String) -> Assessment {
            CallSession::new(self.rules.clone())
                .with_classifier(Some(embedded_classifier()))
                .feed(&text)
        }
    }

    #[derive(uniffi::Object)]
    pub struct DetectorSession {
        inner: Mutex<CallSession>,
    }

    #[uniffi::export]
    impl DetectorSession {
        /// Feed the next piece of transcript / message text.
        pub fn feed(&self, chunk: String) -> Assessment {
            self.inner.lock().unwrap_or_else(|e| e.into_inner()).feed(&chunk)
        }

        pub fn reset(&self) {
            self.inner.lock().unwrap_or_else(|e| e.into_inner()).reset()
        }
    }

    #[uniffi::export]
    pub fn check_payment_ffi(ctx: PaymentContext) -> GuardResult {
        check_payment(&ctx)
    }
}

#[cfg(feature = "ffi")]
pub use ffi::*;
