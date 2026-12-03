# Rhythm Hero

A lightweight 4-lane (`LEFT`, `DOWN`, `UP`, `RIGHT`) Python rhythm game that extracts tempo and beat timestamps from any local audio track using `librosa` and renders an audio-clock-synchronized falling-note highway in `pygame`.

## Features

- **Offline Beatmap Generation:** Automatically detects BPM and beat timestamps from `.mp3`, `.wav`, or `.ogg` files before playback begins.
- **Audio-Clock-Locked Highway:** Falling notes and hit judgments are driven directly by `pygame.mixer.music.get_pos()` rather than frame deltas, preventing audio/visual drift.
- **Live HUD & Results Screen:** Displays BPM, score, combo, accuracy percentage, hit judgment flashes (`PERFECT!`, `GOOD`, `MISS`), and an end-of-track summary with instant replay.
- **CLI & File Picker Support:** Pass an audio file path via the command line or launch with no arguments to pick a track using a file dialog.

## Setup

Requires **Python 3.11+**.

1. Create and activate a virtual environment:

   **Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Game

Launch with a specific audio file (`.mp3`, `.wav`, or `.ogg`):

```bash
python main.py path/to/song.mp3
```

Or launch without arguments to open the file picker:

```bash
python main.py
```

## Controls

### Gameplay
- **Hit Notes:** `Left Arrow`, `Down Arrow`, `Up Arrow`, `Right Arrow`
- **Quit Track:** `Esc` (or close the window)

### Results Screen
- **Replay Track:** `R`, `Enter`, `Space`, or click **REPLAY (R)**
- **Quit Game:** `Q`, `Esc`, or click **QUIT (Q)**

## Timing Windows & Scoring

Hit judgments evaluate the absolute time difference `|song_time - note.timestamp|` against the audio clock:

| Judgment | Timing Window | Points | Combo Effect | Accuracy Weight |
| :--- | :--- | :--- | :--- | :--- |
| `PERFECT` | `<= 60 ms` (`0.060s`) | `+100` | `+1` | `100%` |
| `GOOD` | `<= 130 ms` (`0.130s`) | `+50` | `+1` | `50%` |
| `MISS` | `<= 200 ms` (`0.200s`) early/late press, or unhit past `+130 ms` | `0` | Resets to `0` | `0%` |

## How Beat Detection & Audio-Clock Sync Work

### 1. Beat Extraction (`beatmap.py`)
Before gameplay starts, `generate_beatmap()` loads the audio waveform with `librosa.load()` and runs `librosa.beat.beat_track(..., units="time")`. Internally, `librosa` computes an **onset strength envelope** (measuring spectral flux spikes at transients such as drum hits and note attacks) and uses dynamic programming to estimate the global tempo (BPM) and optimal beat timestamps in seconds. Beats occurring within the first `1.5s` (`MIN_START_TIME`) are filtered out so incoming notes have time to scroll onto the highway, and each remaining beat is assigned a lane (`0–3`) using a deterministic seeded RNG (`seed=42`).

### 2. Audio-Clock Synchronization (`main.py` & `scoring.py`)
In a 60 FPS loop, accumulating frame delta times (`dt`) causes visual notes to gradually drift away from the audio stream. Instead, Rhythm Hero queries the hardware-backed playback position every frame:

```python
song_time = pygame.mixer.music.get_pos() / 1000.0
note_y = HIT_Y - (note.timestamp - song_time) * SCROLL_SPEED
```

With `HIT_Y = 680` px and `SCROLL_SPEED = 450` px/sec (~1.51 seconds of visual lookahead from the top of the `600x800` window), each note reaches `HIT_Y` at its exact `note.timestamp`, and keypresses are evaluated against the same `song_time`.

## Running Tests

Unit tests use synthetic beat timestamps and mocked `librosa` output so no audio assets are required:

```bash
pytest
```

## Project Structure

```text
.
├── AGENTS.md           # Project rules and constraints
├── PLAN.md             # Technical blueprint and milestones
├── README.md           # Setup, controls, and architecture overview
├── requirements.txt    # librosa, numpy, pygame, pytest
├── main.py             # CLI/file-picker entrypoint and 60 FPS Pygame loop
├── beatmap.py          # Audio validation, librosa beat tracking, lane mapping
├── scoring.py          # Timing windows, combo/score math, accuracy tracking
└── tests/
    ├── test_beatmap.py # Unit tests for validation, determinism, mocked librosa
    └── test_scoring.py # Unit tests for PERFECT/GOOD/MISS windows & expiry
```
