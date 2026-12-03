# PLAN.md — Rhythm Hero Technical Blueprint

## 1. System Overview
1. **CLI Launch:** User runs `python main.py path/to/song.mp3`.
2. **Pre-Flight Analysis (~2–5s):** `beatmap.py` loads the audio via `librosa`, extracts global BPM and exact beat timestamps (in seconds), and assigns each beat a deterministic or seeded random arrow lane (`0=LEFT`, `1=DOWN`, `2=UP`, `3=RIGHT`).
3. **Gameplay Loop (60 FPS):** `pygame` starts playing the song and renders 4 vertical lanes with a horizontal **Hit Zone** near the bottom. Notes scroll downward at constant pixel speed and reach the Hit Zone at their exact beat timestamp.
4. **Hit Judgment & Scoring:** Pressing an arrow key checks the closest unhit note in that lane against millisecond timing windows (`PERFECT`, `GOOD`, `MISS`), updates score/combo, and displays a final accuracy summary when the track ends.

---

## 2. Minimal Folder Structure
```text
rhythm-hero/
├── .gitignore              # Ignore .venv/, __pycache__/, *.mp3, *.wav
├── AGENTS.md               # Permanent Antigravity rules
├── PLAN.md                 # This blueprint
├── requirements.txt        # librosa, numpy, pygame, pytest
├── main.py                 # Entrypoint: CLI arg parsing + Pygame main loop
├── beatmap.py              # BPM detection, beat timestamp extraction, lane mapping
├── scoring.py              # Pure-Python hit detection, timing windows, combo/score math
└── tests/
    ├── test_beatmap.py     # Unit tests with mocked librosa output
    └── test_scoring.py     # Unit tests for PERFECT / GOOD / MISS windows & combo resets
```

---

## 3. Core Game Math & Constants
- **Window Size:** `600 x 800` px, `FPS = 60`
- **Lanes:** 4 columns (`LEFT`, `DOWN`, `UP`, `RIGHT`), each `120px` wide, centered horizontally.
- **Hit Zone Y-Coordinate:** `HIT_Y = 680` px
- **Scroll Speed:** `SCROLL_SPEED = 450` px/sec (gives ~1.5 seconds of visual lookahead from top of screen to `HIT_Y`).
- **Note Y-Position Formula (Audio-Clock Locked):**
  ```python
  note_y = HIT_Y - (note.timestamp - current_song_time) * SCROLL_SPEED
  ```
- **Timing Windows (Absolute Delta `|current_song_time - note.timestamp|`):**
  - `PERFECT`: `<= 0.060s` (60 ms) → `+100` pts, `combo += 1`
  - `GOOD`: `<= 0.130s` (130 ms) → `+50` pts, `combo += 1`
  - `MISS` (pressed too early/late within `0.200s`, or note passes `HIT_Y` unhit beyond `+0.130s`): `0` pts, `combo = 0`

---

## 4. 1-Hour Build Milestones (3 x 20-Minute Sprints)

### Milestone 1: Setup, Beatmap Generator & Scoring Engine (20 mins)
- **Deliverables:** `requirements.txt`, `.gitignore`, `beatmap.py`, `scoring.py`, `tests/test_beatmap.py`, `tests/test_scoring.py`.
- **Details:**
  - `beatmap.py`: Define `@dataclass class Note(timestamp: float, lane: int, hit: bool = False)`. Implement `generate_beatmap(audio_path: str, seed: int = 42) -> tuple[float, list[Note]]` using `librosa.load()` and `librosa.beat.beat_track()`. Filter out beats in the first `1.5s` so the player has time to react when the song starts.
  - `scoring.py`: Pure-Python `ScoreState` class handling `register_keypress(lane, song_time, notes)` and `expire_missed_notes(song_time, notes)`.
- **Done When:** `pytest` passes 100%.

### Milestone 2: Pygame Highway, Audio Playback & Input Loop (25 mins)
- **Deliverables:** `main.py`
- **Details:**
  - Validate CLI argument (`sys.argv[1]`) or open a lightweight file picker (`tkinter.filedialog.askopenfilename`) if no path is passed.
  - Display a simple `"Analyzing BPM..."` loading screen while `generate_beatmap()` runs.
  - Start `pygame.mixer.music.play()`, render the 4 lanes, target receptors at `HIT_Y`, falling note rectangles, live HUD (`BPM`, `Score`, `Combo`, last judgment flash like `"PERFECT!"`), and a Game Over / Results screen (`Accuracy %`, `Max Combo`, `Replay` / `Quit`).
- **Done When:** Launching `python main.py <song.mp3>` plays audio in sync with falling notes and responds to arrow keys.

### Milestone 3: Polish & Repo Cleanup (15 mins)
- **Deliverables:** `README.md` with setup instructions, controls, and a brief explanation of how `librosa` onset strength + `pygame` audio-clock sync work.
- **Done When:** Clean `git status` (no audio files or `.venv` committed) and smooth 60 FPS run.