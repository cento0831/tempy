"""Rhythm Hero — Pygame 4-lane rhythm game entrypoint (Milestone 2)."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import os
from pathlib import Path
import sys
import threading
import tkinter as tk
from tkinter import filedialog
from typing import Literal

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame

from beatmap import LANES, NUM_LANES, Note, generate_beatmap, validate_audio_path
from scoring import Judgment, ScoreState

WINDOW_WIDTH: int = 600
WINDOW_HEIGHT: int = 800
FPS: int = 60

LANE_WIDTH: int = 120
HIGHWAY_WIDTH: int = LANE_WIDTH * NUM_LANES
HIGHWAY_X: int = (WINDOW_WIDTH - HIGHWAY_WIDTH) // 2
HIT_Y: int = 680
SCROLL_SPEED: float = 450.0

NOTE_WIDTH: int = 94
NOTE_HEIGHT: int = 24
RECEPTOR_HEIGHT: int = 34
HUD_BAR_HEIGHT: int = 76
JUDGMENT_FLASH_DURATION: float = 0.45

BG_COLOR: tuple[int, int, int] = (14, 16, 28)
HIGHWAY_BG_COLOR: tuple[int, int, int] = (22, 26, 44)
LANE_ALT_COLOR: tuple[int, int, int] = (27, 32, 54)
LANE_DIVIDER_COLOR: tuple[int, int, int] = (48, 56, 88)
HIT_LINE_COLOR: tuple[int, int, int] = (226, 232, 240)
HUD_BG_COLOR: tuple[int, int, int] = (10, 12, 22)
TEXT_PRIMARY: tuple[int, int, int] = (241, 245, 249)
TEXT_MUTED: tuple[int, int, int] = (148, 163, 184)
MISS_NOTE_COLOR: tuple[int, int, int] = (90, 48, 58)

LANE_COLORS: tuple[tuple[int, int, int], ...] = (
    (56, 189, 248),   # LEFT: sky cyan
    (244, 63, 94),    # DOWN: rose pink
    (74, 222, 128),   # UP: emerald green
    (251, 191, 36),   # RIGHT: amber gold
)

JUDGMENT_COLORS: dict[Judgment, tuple[int, int, int]] = {
    "PERFECT": (74, 222, 128),
    "GOOD": (96, 165, 250),
    "MISS": (248, 113, 113),
}

JUDGMENT_LABELS: dict[Judgment, str] = {
    "PERFECT": "PERFECT!",
    "GOOD": "GOOD",
    "MISS": "MISS",
}

KEY_TO_LANE: dict[int, int] = {
    pygame.K_LEFT: 0,
    pygame.K_DOWN: 1,
    pygame.K_UP: 2,
    pygame.K_RIGHT: 3,
}


@dataclass(frozen=True)
class GameFonts:
    """Font bundle shared across loading, gameplay, and results screens."""

    title: pygame.font.Font
    heading: pygame.font.Font
    hud: pygame.font.Font
    small: pygame.font.Font


def create_fonts() -> GameFonts:
    """Initialize Pygame system fonts for UI rendering."""
    return GameFonts(
        title=pygame.font.SysFont("segoeui", 40, bold=True),
        heading=pygame.font.SysFont("segoeui", 28, bold=True),
        hud=pygame.font.SysFont("segoeui", 22, bold=True),
        small=pygame.font.SysFont("segoeui", 16),
    )


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse optional audio file path from the command line."""
    parser = argparse.ArgumentParser(
        description="Rhythm Hero — 4-lane beat-synced rhythm game",
    )
    parser.add_argument(
        "audio_path",
        nargs="?",
        help="Path to an audio file (.mp3, .wav, .ogg). Opens a file picker if omitted.",
    )
    return parser.parse_args(argv)


def pick_audio_file() -> str:
    """Open a lightweight Tkinter file picker and return the chosen path or ''."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        return filedialog.askopenfilename(
            title="Select an Audio Track for Rhythm Hero",
            filetypes=[
                ("Audio Files", "*.mp3 *.wav *.ogg"),
                ("All Files", "*.*"),
            ],
        )
    finally:
        root.destroy()


def resolve_audio_path(raw_path: str | None) -> Path | None:
    """Resolve and validate the audio path from CLI args or the file picker."""
    selected = raw_path if raw_path is not None else pick_audio_file()
    if not selected:
        return None
    return validate_audio_path(selected)


def compute_note_y(note_timestamp: float, song_time: float) -> float:
    """Compute note Y-position directly from the authoritative audio clock.

    Deriving Y from (note_timestamp - song_time) instead of frame dt accumulation
    keeps notes locked to pygame.mixer.music.get_pos() without frame-rate drift.
    """
    return HIT_Y - (note_timestamp - song_time) * SCROLL_SPEED


def lane_center_x(lane: int) -> int:
    """Return the horizontal center pixel coordinate for the given lane index."""
    return HIGHWAY_X + lane * LANE_WIDTH + LANE_WIDTH // 2


def reset_notes(notes: list[Note]) -> None:
    """Clear hit/missed flags on all notes before starting or replaying a track."""
    for note in notes:
        note.hit = False
        note.missed = False


def get_audio_clock_seconds() -> float | None:
    """Read elapsed playback seconds from pygame.mixer.music.get_pos().

    Returns None once playback has stopped (get_pos() returns -1).
    """
    pos_ms = pygame.mixer.music.get_pos()
    if pos_ms < 0:
        return None
    return pos_ms / 1000.0


def draw_arrow_glyph(
    surface: pygame.Surface,
    lane: int,
    center: tuple[int, int],
    radius: int,
    color: tuple[int, int, int],
) -> None:
    """Draw a crisp directional triangle pointing LEFT, DOWN, UP, or RIGHT."""
    cx, cy = center
    half = max(4, radius // 2)
    if lane == 0:  # LEFT
        points = [(cx - radius, cy), (cx + half, cy - radius), (cx + half, cy + radius)]
    elif lane == 1:  # DOWN
        points = [(cx, cy + radius), (cx - radius, cy - half), (cx + radius, cy - half)]
    elif lane == 2:  # UP
        points = [(cx, cy - radius), (cx - radius, cy + half), (cx + radius, cy + half)]
    else:  # RIGHT
        points = [(cx + radius, cy), (cx - half, cy - radius), (cx - half, cy + radius)]
    pygame.draw.polygon(surface, color, points)


def draw_loading_screen(
    screen: pygame.Surface,
    fonts: GameFonts,
    track_name: str,
    dot_count: int,
) -> None:
    """Render the 'Analyzing BPM...' screen while librosa builds the beatmap."""
    screen.fill(BG_COLOR)
    dots = "." * dot_count
    status_surf = fonts.title.render(f"Analyzing BPM{dots}", True, TEXT_PRIMARY)
    status_rect = status_surf.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 20))
    screen.blit(status_surf, status_rect)

    file_surf = fonts.small.render(track_name, True, TEXT_MUTED)
    file_rect = file_surf.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 + 28))
    screen.blit(file_surf, file_rect)

    hint_surf = fonts.small.render("Use Arrow Keys when notes reach the hit line", True, TEXT_MUTED)
    hint_rect = hint_surf.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 80))
    screen.blit(hint_surf, hint_rect)
    pygame.display.flip()


def run_loading_screen(
    screen: pygame.Surface,
    clock: pygame.time.Clock,
    fonts: GameFonts,
    audio_path: Path,
) -> tuple[float, list[Note]] | None:
    """Run generate_beatmap in a worker thread while keeping the window responsive."""
    result: dict[str, object] = {}

    def _worker() -> None:
        try:
            result["data"] = generate_beatmap(str(audio_path))
        except Exception as exc:  # noqa: BLE001 - surface worker exception on main thread
            result["error"] = exc

    worker = threading.Thread(target=_worker, daemon=True)
    worker.start()

    frame = 0
    while worker.is_alive():
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                return None
        dot_count = (frame // 20) % 4
        draw_loading_screen(screen, fonts, audio_path.name, dot_count)
        frame += 1

    if "error" in result:
        raise result["error"]  # type: ignore[misc]
    return result["data"]  # type: ignore[return-value]


def draw_highway(
    screen: pygame.Surface,
    fonts: GameFonts,
    notes: list[Note],
    song_time: float,
    pressed_lanes: set[int],
) -> None:
    """Render the 4-lane highway, hit receptors, and audio-synced falling notes."""
    screen.fill(BG_COLOR)

    highway_rect = pygame.Rect(HIGHWAY_X, HUD_BAR_HEIGHT, HIGHWAY_WIDTH, WINDOW_HEIGHT - HUD_BAR_HEIGHT)
    pygame.draw.rect(screen, HIGHWAY_BG_COLOR, highway_rect)

    for lane in range(NUM_LANES):
        lane_x = HIGHWAY_X + lane * LANE_WIDTH
        if lane % 2 == 1:
            pygame.draw.rect(
                screen,
                LANE_ALT_COLOR,
                pygame.Rect(lane_x, HUD_BAR_HEIGHT, LANE_WIDTH, WINDOW_HEIGHT - HUD_BAR_HEIGHT),
            )
        pygame.draw.line(
            screen,
            LANE_DIVIDER_COLOR,
            (lane_x, HUD_BAR_HEIGHT),
            (lane_x, WINDOW_HEIGHT),
            width=2,
        )

    pygame.draw.line(
        screen,
        LANE_DIVIDER_COLOR,
        (HIGHWAY_X + HIGHWAY_WIDTH, HUD_BAR_HEIGHT),
        (HIGHWAY_X + HIGHWAY_WIDTH, WINDOW_HEIGHT),
        width=2,
    )

    # Horizontal hit line marking exact beat-match Y coordinate.
    pygame.draw.line(
        screen,
        HIT_LINE_COLOR,
        (HIGHWAY_X, HIT_Y),
        (HIGHWAY_X + HIGHWAY_WIDTH, HIT_Y),
        width=2,
    )

    # Target receptors along HIT_Y.
    for lane in range(NUM_LANES):
        cx = lane_center_x(lane)
        receptor_rect = pygame.Rect(0, 0, NOTE_WIDTH, RECEPTOR_HEIGHT)
        receptor_rect.center = (cx, HIT_Y)
        lane_color = LANE_COLORS[lane]
        if lane in pressed_lanes:
            pygame.draw.rect(screen, lane_color, receptor_rect, border_radius=8)
            arrow_color = BG_COLOR
        else:
            pygame.draw.rect(screen, BG_COLOR, receptor_rect, border_radius=8)
            pygame.draw.rect(screen, lane_color, receptor_rect, width=2, border_radius=8)
            arrow_color = lane_color
        draw_arrow_glyph(screen, lane, (cx, HIT_Y), radius=8, color=arrow_color)

        label_surf = fonts.small.render(LANES[lane], True, TEXT_MUTED)
        label_rect = label_surf.get_rect(center=(cx, HIT_Y + 34))
        screen.blit(label_surf, label_rect)

    # Render falling notes derived solely from the audio clock.
    for note in notes:
        if note.hit:
            continue
        note_y = compute_note_y(note.timestamp, song_time)
        if note_y < HUD_BAR_HEIGHT - NOTE_HEIGHT or note_y > WINDOW_HEIGHT + NOTE_HEIGHT:
            continue

        cx = lane_center_x(note.lane)
        note_rect = pygame.Rect(0, 0, NOTE_WIDTH, NOTE_HEIGHT)
        note_rect.center = (cx, int(round(note_y)))
        color = MISS_NOTE_COLOR if note.missed else LANE_COLORS[note.lane]
        pygame.draw.rect(screen, color, note_rect, border_radius=6)
        pygame.draw.rect(screen, TEXT_PRIMARY, note_rect, width=1, border_radius=6)
        draw_arrow_glyph(screen, note.lane, note_rect.center, radius=6, color=BG_COLOR)


def draw_hud(
    screen: pygame.Surface,
    fonts: GameFonts,
    bpm: float,
    score_state: ScoreState,
    show_judgment: bool,
) -> None:
    """Render top HUD (BPM, Score, Combo, Accuracy) and active judgment flash."""
    pygame.draw.rect(screen, HUD_BG_COLOR, pygame.Rect(0, 0, WINDOW_WIDTH, HUD_BAR_HEIGHT))
    pygame.draw.line(screen, LANE_DIVIDER_COLOR, (0, HUD_BAR_HEIGHT), (WINDOW_WIDTH, HUD_BAR_HEIGHT), 2)

    bpm_surf = fonts.hud.render(f"BPM {bpm:.0f}", True, TEXT_MUTED)
    score_surf = fonts.hud.render(f"SCORE {score_state.score:,}", True, TEXT_PRIMARY)
    combo_surf = fonts.hud.render(f"COMBO {score_state.combo}x", True, LANE_COLORS[2])
    acc_surf = fonts.small.render(f"ACC {score_state.accuracy:.1f}%", True, TEXT_MUTED)

    screen.blit(bpm_surf, (20, 14))
    screen.blit(acc_surf, (20, 44))

    score_rect = score_surf.get_rect(midtop=(WINDOW_WIDTH // 2, 22))
    screen.blit(score_surf, score_rect)

    combo_rect = combo_surf.get_rect(topright=(WINDOW_WIDTH - 20, 22))
    screen.blit(combo_surf, combo_rect)

    if show_judgment and score_state.last_judgment is not None:
        judgment = score_state.last_judgment
        flash_surf = fonts.title.render(
            JUDGMENT_LABELS[judgment],
            True,
            JUDGMENT_COLORS[judgment],
        )
        flash_rect = flash_surf.get_rect(center=(WINDOW_WIDTH // 2, HIT_Y - 110))
        screen.blit(flash_surf, flash_rect)


def run_gameplay_loop(
    screen: pygame.Surface,
    clock: pygame.time.Clock,
    fonts: GameFonts,
    audio_path: Path,
    bpm: float,
    notes: list[Note],
) -> tuple[Literal["results", "quit"], ScoreState]:
    """Play audio and run the 60 FPS audio-clock-synced gameplay loop."""
    reset_notes(notes)
    score_state = ScoreState()
    pressed_lanes: set[int] = set()
    judgment_flash_until = 0.0
    last_song_time = 0.0

    pygame.mixer.music.load(str(audio_path))
    pygame.mixer.music.play()

    while True:
        clock.tick(FPS)
        ui_now = pygame.time.get_ticks() / 1000.0
        song_time = get_audio_clock_seconds()
        if song_time is None:
            # Resolve any notes whose +130ms window already elapsed before playback stopped.
            score_state.expire_missed_notes(last_song_time, notes)
            return "results", score_state

        last_song_time = song_time

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.mixer.music.stop()
                return "quit", score_state
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.mixer.music.stop()
                    return "quit", score_state
                lane = KEY_TO_LANE.get(event.key)
                if lane is not None:
                    pressed_lanes.add(lane)
                    # Evaluate keypress against timing windows (PERFECT <=60ms, GOOD <=130ms, MISS <=200ms).
                    if score_state.register_keypress(lane, song_time, notes) is not None:
                        judgment_flash_until = ui_now + JUDGMENT_FLASH_DURATION
            elif event.type == pygame.KEYUP:
                lane = KEY_TO_LANE.get(event.key)
                if lane is not None:
                    pressed_lanes.discard(lane)

        # Auto-miss notes once audio clock passes note.timestamp + GOOD_WINDOW (+130ms).
        if score_state.expire_missed_notes(song_time, notes) > 0:
            judgment_flash_until = ui_now + JUDGMENT_FLASH_DURATION

        draw_highway(screen, fonts, notes, song_time, pressed_lanes)
        draw_hud(
            screen,
            fonts,
            bpm,
            score_state,
            show_judgment=ui_now <= judgment_flash_until,
        )
        pygame.display.flip()


def draw_results_screen(
    screen: pygame.Surface,
    fonts: GameFonts,
    track_name: str,
    bpm: float,
    score_state: ScoreState,
    replay_rect: pygame.Rect,
    quit_rect: pygame.Rect,
    mouse_pos: tuple[int, int],
) -> None:
    """Render the end-of-song results summary with Replay and Quit buttons."""
    screen.fill(BG_COLOR)

    title_surf = fonts.title.render("TRACK COMPLETE", True, TEXT_PRIMARY)
    screen.blit(title_surf, title_surf.get_rect(center=(WINDOW_WIDTH // 2, 110)))

    meta_surf = fonts.small.render(f"{track_name}  •  {bpm:.0f} BPM", True, TEXT_MUTED)
    screen.blit(meta_surf, meta_surf.get_rect(center=(WINDOW_WIDTH // 2, 155)))

    stats = [
        ("SCORE", f"{score_state.score:,}", TEXT_PRIMARY),
        ("ACCURACY", f"{score_state.accuracy:.1f}%", LANE_COLORS[0]),
        ("MAX COMBO", f"{score_state.max_combo}x", LANE_COLORS[2]),
    ]
    y_pos = 235
    for label, value, color in stats:
        label_surf = fonts.small.render(label, True, TEXT_MUTED)
        value_surf = fonts.title.render(value, True, color)
        screen.blit(label_surf, label_surf.get_rect(center=(WINDOW_WIDTH // 2, y_pos)))
        screen.blit(value_surf, value_surf.get_rect(center=(WINDOW_WIDTH // 2, y_pos + 32)))
        y_pos += 92

    breakdown_text = (
        f"PERFECT: {score_state.perfect_count}   "
        f"GOOD: {score_state.good_count}   "
        f"MISS: {score_state.miss_count}"
    )
    breakdown_surf = fonts.hud.render(breakdown_text, True, TEXT_PRIMARY)
    screen.blit(breakdown_surf, breakdown_surf.get_rect(center=(WINDOW_WIDTH // 2, 535)))

    for rect, label, base_color in (
        (replay_rect, "REPLAY (R)", LANE_COLORS[2]),
        (quit_rect, "QUIT (Q)", LANE_COLORS[1]),
    ):
        hovered = rect.collidepoint(mouse_pos)
        fill = base_color if hovered else HIGHWAY_BG_COLOR
        text_color = BG_COLOR if hovered else TEXT_PRIMARY
        pygame.draw.rect(screen, fill, rect, border_radius=10)
        pygame.draw.rect(screen, base_color, rect, width=2, border_radius=10)
        btn_surf = fonts.heading.render(label, True, text_color)
        screen.blit(btn_surf, btn_surf.get_rect(center=rect.center))

    pygame.display.flip()


def run_results_screen(
    screen: pygame.Surface,
    clock: pygame.time.Clock,
    fonts: GameFonts,
    audio_path: Path,
    bpm: float,
    score_state: ScoreState,
) -> Literal["replay", "quit"]:
    """Wait for the player to choose Replay or Quit on the results screen."""
    replay_rect = pygame.Rect(WINDOW_WIDTH // 2 - 205, 630, 185, 58)
    quit_rect = pygame.Rect(WINDOW_WIDTH // 2 + 20, 630, 185, 58)

    while True:
        clock.tick(FPS)
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_r, pygame.K_RETURN, pygame.K_SPACE):
                    return "replay"
                if event.key in (pygame.K_q, pygame.K_ESCAPE):
                    return "quit"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if replay_rect.collidepoint(event.pos):
                    return "replay"
                if quit_rect.collidepoint(event.pos):
                    return "quit"

        draw_results_screen(
            screen,
            fonts,
            audio_path.name,
            bpm,
            score_state,
            replay_rect,
            quit_rect,
            mouse_pos,
        )


def main(argv: Sequence[str] | None = None) -> int:
    """Entrypoint: resolve audio file, analyze BPM, and run the Pygame loop."""
    args = parse_args(argv)
    try:
        audio_path = resolve_audio_path(args.audio_path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if audio_path is None:
        return 0

    pygame.init()
    pygame.mixer.init()
    try:
        screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption(f"Rhythm Hero — {audio_path.name}")
        clock = pygame.time.Clock()
        fonts = create_fonts()

        loaded = run_loading_screen(screen, clock, fonts, audio_path)
        if loaded is None:
            return 0
        bpm, notes = loaded

        while True:
            outcome, score_state = run_gameplay_loop(
                screen,
                clock,
                fonts,
                audio_path,
                bpm,
                notes,
            )
            if outcome == "quit":
                return 0
            action = run_results_screen(screen, clock, fonts, audio_path, bpm, score_state)
            if action == "quit":
                return 0
    finally:
        pygame.mixer.quit()
        pygame.quit()


if __name__ == "__main__":
    raise SystemExit(main())
