//! Streaming call analysis. Mirrors `dadetector/engine.py` exactly (same rules, same maths);
//! `cargo test` and `pytest` check the same sample transcripts.

use std::collections::HashMap;
use std::sync::Arc;

use serde::Serialize;
use unicode_normalization::UnicodeNormalization;

use crate::classifier::Classifier;
use crate::rules::Rules;

/// Only the tail of the transcript is re-scanned on each chunk. Hits are sticky, so this
/// bounds CPU and memory on hour-long calls without losing anything already detected.
pub const SCAN_WINDOW_CHARS: usize = 4000;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize)]
#[serde(rename_all = "lowercase")]
#[cfg_attr(feature = "ffi", derive(uniffi::Enum))]
pub enum RiskLevel {
    Safe,
    Caution,
    High,
    Critical,
}

impl RiskLevel {
    pub fn as_str(&self) -> &'static str {
        match self {
            RiskLevel::Safe => "safe",
            RiskLevel::Caution => "caution",
            RiskLevel::High => "high",
            RiskLevel::Critical => "critical",
        }
    }
}

#[derive(Debug, Clone, Serialize)]
#[cfg_attr(feature = "ffi", derive(uniffi::Record))]
pub struct SignalHit {
    pub id: String,
    pub stage: String,
    pub description: String,
    pub weight: f64,
    pub hard: bool,
    pub evidence: Vec<String>,
    pub first_seen_chunk: u32,
}

#[derive(Debug, Clone, Serialize)]
#[cfg_attr(feature = "ffi", derive(uniffi::Record))]
pub struct StageFlag {
    pub stage: String,
    pub present: bool,
}

#[derive(Debug, Clone, Serialize)]
#[cfg_attr(feature = "ffi", derive(uniffi::Record))]
pub struct Assessment {
    pub score: u8,
    pub level: RiskLevel,
    pub stages: Vec<StageFlag>,
    pub hits: Vec<SignalHit>,
    pub new_hits: Vec<SignalHit>,
    pub advice_en: String,
    pub advice_hi: String,
    /// True only the first time the call crosses into a higher alert level - use this to
    /// fire the full-screen warning / notification so the user is not spammed.
    pub should_alert: bool,
    pub chunks_seen: u32,
    /// Classifier view: mean of the top-k chunk scam probabilities (None without a model).
    pub ml_prob: Option<f64>,
}

pub fn normalize(text: &str) -> String {
    let nfc: String = text.nfc().collect();
    let mut out = String::with_capacity(nfc.len());
    let mut last_space = true;
    for ch in nfc.chars() {
        let ch = match ch {
            '\u{200b}' | '\u{200c}' | '\u{200d}' | '"' | '\u{201c}' | '\u{201d}' => continue,
            '\u{2019}' | '\u{2018}' | '`' => '\'',
            c => c,
        };
        if ch.is_whitespace() {
            if !last_space {
                out.push(' ');
                last_space = true;
            }
            continue;
        }
        last_space = false;
        for lc in ch.to_lowercase() {
            out.push(lc);
        }
    }
    out.trim_end().to_string()
}

fn level_for(rules: &Rules, score: f64) -> RiskLevel {
    let lv = &rules.scoring.levels;
    if score >= lv.critical {
        RiskLevel::Critical
    } else if score >= lv.high {
        RiskLevel::High
    } else if score >= lv.caution {
        RiskLevel::Caution
    } else {
        RiskLevel::Safe
    }
}

/// Combine hits into a 0-100 score. Returns (score, per-script-stage presence).
pub fn score_hits<'a>(
    rules: &Rules,
    hits: impl Iterator<Item = &'a SignalHit>,
    ml_prob: Option<f64>,
) -> (f64, Vec<StageFlag>) {
    let sc = &rules.scoring;
    let mut per_stage: HashMap<&str, f64> = HashMap::new();
    let mut awareness = 0.0;
    let mut hard_count = 0usize;
    for h in hits {
        if h.stage == "awareness" {
            awareness += h.weight;
            continue;
        }
        *per_stage.entry(h.stage.as_str()).or_default() += h.weight;
        hard_count += h.hard as usize;
    }

    let mut raw: f64 = per_stage
        .iter()
        .map(|(s, v)| v.min(*sc.stage_cap.get(*s).unwrap_or(v)))
        .sum();

    let stages: Vec<StageFlag> = sc
        .script_stages
        .iter()
        .map(|s| StageFlag {
            stage: s.clone(),
            present: per_stage.get(s.as_str()).copied().unwrap_or(0.0) > 0.0,
        })
        .collect();
    let n = stages.iter().filter(|s| s.present).count();
    raw += sc.combo_bonus.get(&n.to_string()).copied().unwrap_or(0.0);

    let has = |name: &str| stages.iter().any(|s| s.stage == name && s.present);
    if has("isolation") && has("extraction") {
        raw += sc.isolation_extraction_bonus;
    }
    if hard_count >= sc.multi_hard_min {
        raw += sc.multi_hard_bonus;
    }
    if awareness != 0.0 {
        let floor = sc.awareness_floor_per_hard * hard_count as f64;
        raw = (raw + awareness).max(raw.min(floor));
    }
    if let Some(p) = ml_prob {
        if p > sc.ml_threshold {
            raw += sc.ml_weight * (p - sc.ml_threshold) / (1.0 - sc.ml_threshold);
        }
    }
    let raw = raw.max(0.0);
    (100.0 * (1.0 - (-raw / sc.curve_k).exp()), stages)
}

/// Stateful analyser for one call. Not thread-safe by itself; the FFI wrapper adds a Mutex.
pub struct CallSession {
    rules: Arc<Rules>,
    text: String, // normalised transcript (bounded, see SCAN_WINDOW_CHARS)
    hits: Vec<SignalHit>,
    chunks: u32,
    alerted: Option<RiskLevel>,
    alert_threshold: RiskLevel,
    classifier: Option<Arc<Classifier>>,
    ml_top: Vec<f64>, // top-k chunk probabilities, descending (bounded memory)
}

impl CallSession {
    pub fn new(rules: Arc<Rules>) -> Self {
        Self {
            rules,
            text: String::new(),
            hits: Vec::new(),
            chunks: 0,
            alerted: None,
            alert_threshold: RiskLevel::High,
            classifier: None,
            ml_top: Vec::new(),
        }
    }

    pub fn with_classifier(mut self, clf: Option<Arc<Classifier>>) -> Self {
        self.classifier = clf;
        self
    }

    fn ml_prob(&self) -> Option<f64> {
        if self.ml_top.is_empty() {
            None
        } else {
            Some(self.ml_top.iter().sum::<f64>() / self.ml_top.len() as f64)
        }
    }

    pub fn with_alert_threshold(mut self, level: RiskLevel) -> Self {
        self.alert_threshold = level;
        self
    }

    pub fn feed(&mut self, chunk: &str) -> Assessment {
        let chunk = normalize(chunk);
        if !chunk.is_empty() {
            if !self.text.is_empty() {
                self.text.push(' ');
            }
            self.text.push_str(&chunk);
            self.chunks += 1;
            if let Some(clf) = &self.classifier {
                let p = clf.prob(&chunk);
                let k = self.rules.scoring.ml_top_k.max(1);
                let pos = self.ml_top.partition_point(|&x| x >= p);
                self.ml_top.insert(pos, p);
                self.ml_top.truncate(k);
            }
        }
        // Keep only the last SCAN_WINDOW_CHARS characters (char-boundary safe).
        let n_chars = self.text.chars().count();
        if n_chars > SCAN_WINDOW_CHARS {
            let cut = self
                .text
                .char_indices()
                .nth(n_chars - SCAN_WINDOW_CHARS)
                .map(|(i, _)| i)
                .unwrap_or(0);
            self.text.drain(..cut);
        }

        let mut new_hits = Vec::new();
        for sig in &self.rules.signals {
            let evidence = sig.find(&self.text);
            if evidence.is_empty() {
                continue;
            }
            if let Some(h) = self.hits.iter_mut().find(|h| h.id == sig.id) {
                for e in evidence {
                    if !h.evidence.contains(&e) {
                        h.evidence.push(e);
                    }
                }
                continue;
            }
            let mut ev: Vec<String> = Vec::new();
            for e in evidence {
                if !ev.contains(&e) {
                    ev.push(e);
                }
            }
            let hit = SignalHit {
                id: sig.id.clone(),
                stage: sig.stage.clone(),
                description: sig.description.clone(),
                weight: sig.weight,
                hard: sig.hard,
                evidence: ev,
                first_seen_chunk: self.chunks,
            };
            self.hits.push(hit.clone());
            new_hits.push(hit);
        }

        let ml_prob = self.ml_prob();
        let (score, stages) = score_hits(&self.rules, self.hits.iter(), ml_prob);
        let level = level_for(&self.rules, score);
        let should_alert = level >= self.alert_threshold && self.alerted.is_none_or(|a| level > a);
        if should_alert {
            self.alerted = Some(level);
        }
        let advice = self.rules.advice.get(level.as_str());
        Assessment {
            score: score.round().clamp(0.0, 100.0) as u8,
            level,
            stages,
            hits: self.hits.clone(),
            new_hits,
            advice_en: advice.map(|a| a.en.clone()).unwrap_or_default(),
            advice_hi: advice.map(|a| a.hi.clone()).unwrap_or_default(),
            should_alert,
            chunks_seen: self.chunks,
            ml_prob: ml_prob.map(|p| (p * 10_000.0).round() / 10_000.0),
        }
    }

    pub fn reset(&mut self) {
        self.text.clear();
        self.hits.clear();
        self.chunks = 0;
        self.alerted = None;
        self.ml_top.clear();
    }
}
