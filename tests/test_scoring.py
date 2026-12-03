"""Unit tests for pure-Python hit detection and scoring logic."""

from __future__ import annotations

import pytest

from beatmap import Note
from scoring import ScoreState


def test_perfect_hit_within_60ms_window() -> None:
    notes = [Note(timestamp=2.000, lane=0), Note(timestamp=2.500, lane=1)]
    state = ScoreState()

    # Early boundary (-60ms) and late boundary (+59ms)
    assert state.register_keypress(lane=0, song_time=1.940, notes=notes) == "PERFECT"
    assert state.register_keypress(lane=1, song_time=2.559, notes=notes) == "PERFECT"

    assert notes[0].hit is True
    assert notes[1].hit is True
    assert state.score == 200
    assert state.combo == 2
    assert state.max_combo == 2
    assert state.perfect_count == 2
    assert state.last_judgment == "PERFECT"
    assert state.accuracy == pytest.approx(100.0)


def test_good_hit_between_60ms_and_130ms() -> None:
    notes = [Note(timestamp=2.000, lane=2), Note(timestamp=3.000, lane=3)]
    state = ScoreState()

    assert state.register_keypress(lane=2, song_time=2.061, notes=notes) == "GOOD"
    assert state.register_keypress(lane=3, song_time=2.870, notes=notes) == "GOOD"

    assert notes[0].hit is True
    assert notes[1].hit is True
    assert state.score == 100
    assert state.combo == 2
    assert state.good_count == 2
    assert state.last_judgment == "GOOD"
    assert state.accuracy == pytest.approx(50.0)


def test_miss_on_early_or_late_keypress_resets_combo() -> None:
    notes = [
        Note(timestamp=2.000, lane=0),
        Note(timestamp=2.500, lane=0),
        Note(timestamp=3.000, lane=1),
    ]
    state = ScoreState()

    assert state.register_keypress(lane=0, song_time=2.000, notes=notes) == "PERFECT"
    assert state.register_keypress(lane=0, song_time=2.510, notes=notes) == "PERFECT"
    assert state.combo == 2
    assert state.max_combo == 2

    # 150ms early is inside 200ms miss window -> MISS, resets combo but preserves max_combo
    assert state.register_keypress(lane=1, song_time=2.850, notes=notes) == "MISS"
    assert notes[2].hit is False
    assert notes[2].missed is True
    assert state.score == 200
    assert state.combo == 0
    assert state.max_combo == 2
    assert state.miss_count == 1
    assert state.last_judgment == "MISS"


def test_stray_keypress_outside_window_or_wrong_lane_is_ignored() -> None:
    notes = [Note(timestamp=2.000, lane=0)]
    state = ScoreState()

    assert state.register_keypress(lane=1, song_time=2.000, notes=notes) is None
    assert state.register_keypress(lane=0, song_time=1.790, notes=notes) is None
    assert notes[0].hit is False
    assert notes[0].missed is False
    assert state.total_judged == 0


def test_register_keypress_picks_closest_unhit_note_in_lane() -> None:
    notes = [
        Note(timestamp=2.000, lane=0),
        Note(timestamp=2.250, lane=0),
    ]
    state = ScoreState()

    assert state.register_keypress(lane=0, song_time=2.240, notes=notes) == "PERFECT"
    assert notes[0].hit is False
    assert notes[1].hit is True

    # Pressing again at 2.240 cannot re-hit notes[1]
    assert state.register_keypress(lane=0, song_time=2.240, notes=notes) is None


def test_expire_missed_notes_is_idempotent() -> None:
    notes = [
        Note(timestamp=2.000, lane=0),
        Note(timestamp=2.500, lane=1),
        Note(timestamp=3.000, lane=2),
    ]
    state = ScoreState()
    assert state.register_keypress(lane=0, song_time=2.000, notes=notes) == "PERFECT"
    assert state.combo == 1

    # Exactly at +130ms boundary is still hittable, not expired yet
    assert state.expire_missed_notes(song_time=2.630, notes=notes) == 0
    assert notes[1].missed is False

    # Past +130ms expires note 1, leaves note 2 active
    assert state.expire_missed_notes(song_time=2.631, notes=notes) == 1
    assert notes[1].missed is True
    assert notes[2].missed is False
    assert state.combo == 0
    assert state.max_combo == 1
    assert state.miss_count == 1
    assert state.last_judgment == "MISS"

    # Subsequent frame at same or slightly later time does not double-count
    assert state.expire_missed_notes(song_time=2.700, notes=notes) == 0
    assert state.miss_count == 1
