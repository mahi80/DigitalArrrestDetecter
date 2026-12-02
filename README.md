# Digital Arrest Detector

On-device detection of India's **"digital arrest"** scam: fake CBI/police/customs callers who keep victims on WhatsApp/Skype video calls and get them to transfer money "for verification".

It works in **English, Hindi (Devanagari) and Hinglish** and has two parts:

1. **Call/chat analyser**: follows the scam *script* (impersonation → accusation → isolation → extraction) and gives a 0–100 risk score with a bilingual warning.
2. **UPI intent guard**: decides *allow / warn / hold / stop* right before the UPI PIN, from **context alone** (unknown video caller, 45-minute call, AnyDesk running, "RBI verification" note...). It needs no call audio, so it works on stock Android and iOS.

```
            ┌──────────────── rules/rules.json (single source of truth, hot-updatable) ───────────────┐
            │                                                                                        │
   ┌────────▼─────────┐  UniFFI   ┌──────────────────┐        ┌────────────────────────────────────┐ │
   │ core/ (Rust)     ├──────────►│ Android (Kotlin) │        │ dadetector/ (Python)               │◄┘
   │ ~1.7 MB .so      │           │ iOS (Swift)      │        │ rule authoring, tests, bank API,   │
   │ ~13 MB RAM       │           │ bank-app SDK     │        │ live web demo                      │
   └──────────────────┘           └──────────────────┘        └────────────────────────────────────┘
```

## Status (v0.1)

| Piece | State |
|---|---|
| Rules: 16 signals, 4 stages, EN/HI/Hinglish | ✅ |
| Rust core + UPI guard + CLI | ✅ 7 tests, matches Python on every chunk |
| Kotlin + Swift bindings (UniFFI) | ✅ generated in `bindings/` |
| Python harness, FastAPI + WebSocket, live demo page | ✅ 20 tests |
| Android app: call watch, payment shield overlay, scam-message alerts | ✅ builds in CI (APK artifact); device testing next |
| On-device text classifier, LLM benchmark (BitNet vs Qwen 0.6B on Hindi) | ⏳ |
| iOS app, bank SDK packaging | ⏳ |

Measured on Linux x86_64, release build: **1.7 MB** shared library and **~13 MB peak RAM**. An 11-line scam call takes ~30 ms in total, including process start. A 3,000-chunk call takes ~3 ms per chunk, because only the last 4,000 characters are re-scanned.

## Quick start

```bash
# Python harness + live demo
pip install -e ".[dev]"
pytest
uvicorn dadetector.api:app --reload      # open http://localhost:8000 → "Play sample" or speak (Chrome)

# Rust core
cd core
cargo test
cat ../rules/samples.json | python -c "import json,sys;print('\n'.join(json.load(sys.stdin)['scam_hinglish']))" \
  | cargo run -q --release --bin dad-cli -- --summary
echo '{"amount":250000,"on_active_call":true,"is_video_call":true,"call_duration_min":45,"remark":"RBI verification"}' \
  | cargo run -q --release --bin dad-cli -- --upi
```

### Using the core from Kotlin / Swift

```kotlin
val detector = Detector()                       // or Detector.fromRulesJson(downloadedJson)
val call = detector.newSession()
val a = call.feed("aap abhi se digital arrest mein hain, call mat katna")
if (a.shouldAlert) showFullScreenWarning(a.adviceHi, a.adviceEn)

val g = checkPaymentFfi(PaymentContext(amount = 250000.0, onActiveCall = true, callerInContacts = false, /* … */))
if (g.decision == Decision.STOP) blockPinScreen(g.messageHi)
```

```swift
let call = Detector().newSession()
let a = call.feed(chunk: transcriptChunk)
```

Build for devices: `scripts/build_android.sh` (cargo-ndk) and `scripts/build_ios.sh` (XCFramework, macOS).

## Android app (`android/`)

| Component | What it does |
|---|---|
| `CallNotificationListener` | From notifications only: ongoing WhatsApp / Telegram / Skype / Signal / Meet / phone call, caller saved or unknown, video vs voice, duration; AnyDesk / TeamViewer sessions and screen sharing; message previews fed to the Rust detector (alerts on scam text) |
| `GuardAccessibilityService` | Sees only *which app is in front* (`canRetrieveWindowContent=false`). When a UPI / bank app opens during a suspicious call, it runs the payment guard and covers the app with a full-screen Hindi + English warning: forced wait (2 min hold / 60 s stop), **Call 1930**, **Call family**, **Go back** |
| `MainActivity` | Setup checklist, family number, installed remote-access apps, live call status, built-in demos |

- **No `INTERNET` permission**: nothing can leave the phone.
- Only dependency is JNA (for UniFFI). No AndroidX or Compose. minSdk 26, targetSdk 35.
- Get the APK from the latest CI run (*Actions → build → digital-arrest-guard-apks*), or build locally with `scripts/build_android.sh`.
- Sideloaded apps on Android 13+ need *App info → ⋮ → Allow restricted settings* before accessibility can be enabled.

## What the apps can and cannot see

Ordinary apps **cannot hear WhatsApp, Telegram or phone-call audio**. On Android, voice-call audio is excluded from `AudioPlaybackCapture`, and call recording needs privileged, pre-installed permissions. iOS allows even less. The design therefore detects the scam from what *is* visible:

| Signal | Android | iOS |
|---|---|---|
| Ongoing WhatsApp / Telegram / Skype call, caller unknown, call length | Notification listener | ✗ |
| Screen-share / AnyDesk / bank app opened during the call | Accessibility service | ✗ |
| Scam text in chat messages (fake "CBI notice", "FIR copy") | Notification listener → `feed()` | ✗ |
| Payment-time context | ✅ app / bank SDK | ✅ bank SDK |
| Caller number reputation | Call screening service | Call Directory / Live Caller ID |
| Live call audio | Only as OEM / telecom pre-installed app | ✗ |

Distribution note: Google Play restricts accessibility-service use outside accessibility purposes. The bank-SDK route (the guard runs inside the bank's own app, at the PIN screen) avoids this.

## Edge ML plan

- **Always on:** rules (this repo) plus a tiny int8 multilingual text classifier (5–25 MB) for paraphrases the rules miss.
- **On escalation only:** a small LLM second opinion (`dadetector/llm_judge.py` already supports any OpenAI-compatible endpoint). Candidates are Microsoft BitNet b1.58 2B4T (~0.4 GB non-embedding memory, bitnet.cpp runtime, English-centric) and Qwen3-0.6B Q4 (llama.cpp, stronger Hindi). Benchmark both on Hindi/Hinglish transcripts before choosing.
- **Speech-to-text** (only where audio is available: OEM builds, speakerphone mode): a streaming on-device model via sherpa-onnx or Vosk Hindi.

## Editing rules

1. Edit `rules/rules.json`. Patterns must work in both Python `re` and Rust `regex`, so no look-around and no back-references. Devanagari entries are plain substrings.
2. `python scripts/gen_expected.py` regenerates the parity fixture.
3. `pytest && (cd core && cargo test)`.

Apps can download a newer `rules.json` and load it with `Detector.fromRulesJson(...)`, with no app update needed.

## Helpline

India cybercrime helpline **1930** · report at **cybercrime.gov.in** · report fraud calls via **Sanchar Saathi (Chakshu)**.
