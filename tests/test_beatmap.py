"""Unit tests for beatmap generation and validation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from beatmap import MIN_START_TIME, NUM_LANES, Note, build_notes, generate_beatmap, validate_audio_path


def test_validate_audio_path_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.mp3"
    with pytest.raises(FileNotFoundError):
        validate_audio_path(missing)


@pytest.mark.parametrize("filename", ["track.txt", "track.flac", "track.aac"])
def test_validate_audio_path_unsupported_extension(tmp_path: Path, filename: str) -> None:
    bad_file = tmp_path / filename
    bad_file.write_bytes(b"not audio")
    with pytest.raises(ValueError, match="Unsupported audio format"):
        validate_audio_path(bad_file)


@pytest.mark.parametrize("filename", ["song.mp3", "song.wav", "song.ogg", "SONG.MP3"])
def test_validate_audio_path_supported_extensions(tmp_path: Path, filename: str) -> None:
    audio_file = tmp_path / filename
    audio_file.write_bytes(b"fake")
    assert validate_audio_path(audio_file) == audio_file


def test_build_notes_filters_early_beats_and_is_deterministic() -> None:
    beats = [0.4, 0.9, 1.49, 1.5, 2.0, 2.5, 3.0]
    notes_a = build_notes(beats, seed=42)
    notes_b = build_notes(beats, seed=42)

    assert notes_a == notes_b
    assert [n.timestamp for n in notes_a] == [1.5, 2.0, 2.5, 3.0]
    assert all(n.timestamp >= MIN_START_TIME for n in notes_a)
    assert all(0 <= n.lane < NUM_LANES for n in notes_a)
    assert all(isinstance(n, Note) and not n.hit and not n.missed for n in notes_a)


def test_generate_beatmap_with_mocked_librosa(tmp_path: Path) -> None:
    audio_file = tmp_path / "demo.mp3"
    audio_file.write_bytes(b"placeholder")

    fake_waveform = np.zeros(22050, dtype=np.float32)
    fake_tempo = np.array([124.5])
    fake_beats = np.array([0.5, 1.0, 1.5, 2.0, 2.5, 3.0])

    with (
        patch("beatmap.librosa.load", return_value=(fake_waveform, 22050)) as mock_load,
        patch(
            "beatmap.librosa.beat.beat_track",
            return_value=(fake_tempo, fake_beats),
        ) as mock_beat_track,
    ):
        bpm, notes = generate_beatmap(str(audio_file), seed=7)

    mock_load.assert_called_once_with(str(audio_file))
    mock_beat_track.assert_called_once_with(y=fake_waveform, sr=22050, units="time")
    assert isinstance(bpm, float)
    assert bpm == pytest.approx(124.5)
    assert [n.timestamp for n in notes] == [1.5, 2.0, 2.5, 3.0]
    assert all(0 <= n.lane < NUM_LANES for n in notes)
