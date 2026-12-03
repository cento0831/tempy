# AGENTS.md — Rhythm Hero (1-Hour MVP Rules)

## 1. Project Identity & Scope Constraint
- **Project:** Rhythm Hero — a lightweight Python rhythm game that detects BPM/beats from a user-supplied audio file and maps them to a 4-lane (`LEFT`, `DOWN`, `UP`, `RIGHT`) falling-note highway.
- **Time Box:** 1-hour MVP. Reject over-engineering. No web servers, no databases, no external UI frameworks, no custom shaders.

## 2. Workflow & Collaboration Rules
- **Milestone-Only Edits:** Implement only the exact milestone requested. Do not refactor unrelated working files.
- **Short, Focused Functions:** Keep functions single-purpose with strict Python 3.11+ type hints.
- **Explain Timing Math:** Add brief inline comments explaining audio clock synchronization (`pygame.mixer.music.get_pos()`) and hit-window math.
- **Verify Before Finishing:** Run `pytest` and test-run the CLI/game launch before marking any milestone complete.

## 3. Tech Stack & Architecture
- **Language:** Python 3.11+
- **Audio Analysis:** `librosa` + `numpy` (offline beat/tempo extraction before gameplay starts).
- **Game Loop & Audio Playback:** `pygame` (60 FPS rendering, `pygame.mixer.music` for audio playback, `pygame.key` for arrow key input).
- **Supported Formats:** `.wav`, `.mp3`, `.ogg` (validate file existence and extension cleanly before loading).
- **Audio Sync Rule (CRITICAL):** NEVER drive note positions using frame counts or `dt` accumulation alone—audio drift will break sync. Always derive note Y-positions directly from the authoritative audio clock (`pygame.mixer.music.get_pos() / 1000.0`).

## 4. Testing & Verification
- Every non-UI module (`beatmap.py`, `scoring.py`) MUST have `pytest` unit tests using synthetic beat timestamps (do not commit large `.mp3` files to the repo).
- Keep `.venv/`, `__pycache__/`, and `*.mp3` / `*.wav` out of Git via `.gitignore`.