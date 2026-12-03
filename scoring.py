"""Pure-Python hit detection, timing windows, and combo/score tracking."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from beatmap import Note

# Timing windows evaluated against the authoritative audio clock:
# song_time = pygame.mixer.music.get_pos() / 1000.0
# Using |song_time - note.timestamp| prevents frame-rate drift from affecting hit accuracy.
PERFECT_WINDOW: float = 0.060
GOOD_WINDOW: float = 0.130
MISS_WINDOW: float = 0.200
_TIME_EPSILON: float = 1e-9  # Guards exact float boundary checks (e.g., 2.0 - 1.94 == 0.06000000000000005)

PERFECT_POINTS: int = 100
GOOD_POINTS: int = 50

Judgment = Literal["PERFECT", "GOOD", "MISS"]


@dataclass
class ScoreState:
    """Tracks score, combo, judgment counts, and overall accuracy."""

    score: int = 0
    combo: int = 0
    max_combo: int = 0
    perfect_count: int = 0
    good_count: int = 0
    miss_count: int = 0
    last_judgment: Judgment | None = None

    @property
    def total_judged(self) -> int:
        """Return total number of notes resolved as PERFECT, GOOD, or MISS."""
        return self.perfect_count + self.good_count + self.miss_count

    @property
    def accuracy(self) -> float:
        """Return accuracy percentage (PERFECT=100%, GOOD=50%, MISS=0%)."""
        if self.total_judged == 0:
            return 100.0
        weighted_hits = self.perfect_count + 0.5 * self.good_count
        return (weighted_hits / self.total_judged) * 100.0

    def _record_hit(self, judgment: Literal["PERFECT", "GOOD"], points: int) -> Judgment:
        self.score += points
        self.combo += 1
        self.max_combo = max(self.max_combo, self.combo)
        if judgment == "PERFECT":
            self.perfect_count += 1
        else:
            self.good_count += 1
        self.last_judgment = judgment
        return judgment

    def _record_miss(self) -> Judgment:
        self.combo = 0
        self.miss_count += 1
        self.last_judgment = "MISS"
        return "MISS"

    def register_keypress(
        self,
        lane: int,
        song_time: float,
        notes: list[Note],
    ) -> Judgment | None:
        """Judge the closest active note in `lane` against `song_time`."""
        candidates = [
            note
            for note in notes
            if note.lane == lane
            and not note.hit
            and not note.missed
            and abs(song_time - note.timestamp) <= MISS_WINDOW + _TIME_EPSILON
        ]
        if not candidates:
            return None

        target = min(
            candidates,
            key=lambda note: (abs(song_time - note.timestamp), note.timestamp),
        )
        # Signed timing error is collapsed to absolute delta for symmetric early/late windows.
        delta = abs(song_time - target.timestamp)

        if delta <= PERFECT_WINDOW + _TIME_EPSILON:
            target.hit = True
            return self._record_hit("PERFECT", PERFECT_POINTS)
        if delta <= GOOD_WINDOW + _TIME_EPSILON:
            target.hit = True
            return self._record_hit("GOOD", GOOD_POINTS)

        target.missed = True
        return self._record_miss()

    def expire_missed_notes(self, song_time: float, notes: list[Note]) -> int:
        """Mark unhit notes past +GOOD_WINDOW as missed and reset combo."""
        expired = 0
        for note in notes:
            if note.hit or note.missed:
                continue
            # Once audio clock passes note.timestamp + 0.130s, the note can no longer be hit.
            if song_time - note.timestamp > GOOD_WINDOW + _TIME_EPSILON:
                note.missed = True
                self._record_miss()
                expired += 1
        return expired
