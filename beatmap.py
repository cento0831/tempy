"""Offline beatmap generation from audio files using librosa."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
import random

import librosa
import numpy as np

LANES: tuple[str, ...] = ("LEFT", "DOWN", "UP", "RIGHT")
NUM_LANES: int = len(LANES)
SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".wav", ".mp3", ".ogg"})
MIN_START_TIME: float = 1.5


@dataclass
class Note:
    """Single falling-note event aligned to a beat timestamp in seconds."""

    timestamp: float
    lane: int
    hit: bool = False
    missed: bool = False


def validate_audio_path(audio_path: str | Path) -> Path:
    """Validate that the audio file exists and uses a supported format."""
    path = Path(audio_path)
    if not path.is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(
            f"Unsupported audio format '{path.suffix}'. Supported formats: {supported}"
        )
    return path


def extract_beats(audio_path: Path) -> tuple[float, list[float]]:
    """Load audio via librosa and return (bpm, beat_timestamps_sec)."""
    waveform, sample_rate = librosa.load(str(audio_path))
    tempo, beat_times = librosa.beat.beat_track(
        y=waveform,
        sr=sample_rate,
        units="time",
    )
    # librosa >= 0.10 may return tempo as a 1-element ndarray instead of a scalar float.
    tempo_array = np.atleast_1d(tempo)
    bpm = float(tempo_array[0]) if tempo_array.size > 0 else 0.0
    timestamps = [float(t) for t in beat_times]
    return bpm, timestamps


def build_notes(
    beat_timestamps: Sequence[float],
    seed: int = 42,
    min_start_time: float = MIN_START_TIME,
) -> list[Note]:
    """Filter early beats and map remaining timestamps to deterministic lanes."""
    rng = random.Random(seed)
    # Drop beats during the opening lookahead window so players can react to incoming notes.
    valid_timestamps = sorted(float(ts) for ts in beat_timestamps if ts >= min_start_time)
    return [Note(timestamp=ts, lane=rng.randrange(NUM_LANES)) for ts in valid_timestamps]


def generate_beatmap(audio_path: str, seed: int = 42) -> tuple[float, list[Note]]:
    """Analyze an audio file and return (detected_bpm, sorted_notes)."""
    validated_path = validate_audio_path(audio_path)
    bpm, beat_timestamps = extract_beats(validated_path)
    notes = build_notes(beat_timestamps, seed=seed)
    return bpm, notes
