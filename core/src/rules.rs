//! Rules loaded from `rules/rules.json` (embedded at compile time; can be hot-swapped
//! at runtime with `Engine::from_json` when the app downloads a newer rules file).

use std::collections::HashMap;

use regex::{Regex, RegexBuilder};
use serde::Deserialize;

pub const EMBEDDED_RULES: &str = include_str!("../../rules/rules.json");

#[derive(Debug, Clone, Deserialize)]
pub struct Bilingual {
    pub en: String,
    pub hi: String,
}

#[derive(Debug, Clone, Deserialize)]
pub struct Levels {
    pub caution: f64,
    pub high: f64,
    pub critical: f64,
}

#[derive(Debug, Clone, Deserialize)]
pub struct Scoring {
    pub script_stages: Vec<String>,
    pub stage_cap: HashMap<String, f64>,
    pub combo_bonus: HashMap<String, f64>,
    pub isolation_extraction_bonus: f64,
    pub multi_hard_bonus: f64,
    pub multi_hard_min: usize,
    pub awareness_floor_per_hard: f64,
    pub curve_k: f64,
    pub levels: Levels,
    pub ml_weight: f64,
    pub ml_top_k: usize,
    pub ml_threshold: f64,
}

#[derive(Debug, Clone, Deserialize)]
struct RawSignal {
    id: String,
    stage: String,
    weight: f64,
    hard: bool,
    description: String,
    latin: Vec<String>,
    devanagari: Vec<String>,
}

#[derive(Debug, Clone, Deserialize)]
struct RawRules {
    version: String,
    stages: HashMap<String, Bilingual>,
    scoring: Scoring,
    advice: HashMap<String, Bilingual>,
    signals: Vec<RawSignal>,
}

#[derive(Debug)]
pub struct Signal {
    pub id: String,
    pub stage: String,
    pub weight: f64,
    pub hard: bool,
    pub description: String,
    latin: Vec<Regex>,
    devanagari: Vec<String>,
}

impl Signal {
    /// Matched snippets, in pattern order (empty if the signal is absent).
    pub fn find(&self, text: &str) -> Vec<String> {
        let mut out = Vec::new();
        for rx in &self.latin {
            if let Some(m) = rx.find(text) {
                out.push(m.as_str().to_string());
            }
        }
        for n in &self.devanagari {
            if text.contains(n.as_str()) {
                out.push(n.clone());
            }
        }
        out
    }
}

#[derive(Debug)]
pub struct Rules {
    pub version: String,
    pub stages: HashMap<String, Bilingual>,
    pub scoring: Scoring,
    pub advice: HashMap<String, Bilingual>,
    pub signals: Vec<Signal>,
}

#[derive(Debug)]
pub enum RulesError {
    Json(String),
    Regex { signal: String, pattern: String, error: String },
}

impl std::fmt::Display for RulesError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            RulesError::Json(e) => write!(f, "invalid rules json: {e}"),
            RulesError::Regex { signal, pattern, error } => {
                write!(f, "bad regex in signal {signal}: {pattern}: {error}")
            }
        }
    }
}

impl std::error::Error for RulesError {}

impl Rules {
    pub fn from_json(json: &str) -> Result<Self, RulesError> {
        let raw: RawRules = serde_json::from_str(json).map_err(|e| RulesError::Json(e.to_string()))?;
        let mut signals = Vec::with_capacity(raw.signals.len());
        for s in raw.signals {
            let mut latin = Vec::with_capacity(s.latin.len());
            for p in &s.latin {
                let rx = RegexBuilder::new(p)
                    .case_insensitive(true)
                    // Keep compiled automata small on low-RAM phones.
                    .size_limit(2 * 1024 * 1024)
                    .dfa_size_limit(1024 * 1024)
                    .build()
                    .map_err(|e| RulesError::Regex {
                        signal: s.id.clone(),
                        pattern: p.clone(),
                        error: e.to_string(),
                    })?;
                latin.push(rx);
            }
            signals.push(Signal {
                id: s.id,
                stage: s.stage,
                weight: s.weight,
                hard: s.hard,
                description: s.description,
                latin,
                devanagari: s.devanagari,
            });
        }
        Ok(Rules {
            version: raw.version,
            stages: raw.stages,
            scoring: raw.scoring,
            advice: raw.advice,
            signals,
        })
    }

    pub fn embedded() -> Self {
        Self::from_json(EMBEDDED_RULES).expect("embedded rules.json must be valid")
    }
}
