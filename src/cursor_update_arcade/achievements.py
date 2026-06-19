"""A full achievement + leaderboard + lifetime-stats engine.

For updating one package. With persistence to disk. With secret unlocks.

This is the load-bearing joke of the entire repository, so naturally it is
the most carefully engineered file. It is gi-free and side-effect-free except
for the explicit load/save calls, which means the entire progression system
can be unit tested without a GPU, a display, or a working copy of Cursor.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


def _state_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "cursor-update-arcade"


def profile_path() -> Path:
    # Overridable for tests so we never stomp a real player's hard-won glory.
    override = os.environ.get("CURSOR_ARCADE_PROFILE")
    return Path(override) if override else _state_dir() / "profile.json"


@dataclass
class Profile:
    """Everything we remember about your apt-running career."""

    total_runs: int = 0
    total_updates: int = 0
    already_current: int = 0
    failures: int = 0
    fastest_seconds: float | None = None
    slowest_seconds: float | None = None
    best_score: int = 0
    lifetime_score: int = 0
    konami_count: int = 0
    chaos_count: int = 0
    night_runs: int = 0
    themes_seen: list[str] = field(default_factory=list)
    unlocked: list[str] = field(default_factory=list)
    leaderboard: list[dict] = field(default_factory=list)  # fastest successful updates

    def to_dict(self) -> dict:
        return {
            "total_runs": self.total_runs,
            "total_updates": self.total_updates,
            "already_current": self.already_current,
            "failures": self.failures,
            "fastest_seconds": self.fastest_seconds,
            "slowest_seconds": self.slowest_seconds,
            "best_score": self.best_score,
            "lifetime_score": self.lifetime_score,
            "konami_count": self.konami_count,
            "chaos_count": self.chaos_count,
            "night_runs": self.night_runs,
            "themes_seen": self.themes_seen,
            "unlocked": self.unlocked,
            "leaderboard": self.leaderboard,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Profile":
        known = cls().to_dict().keys()
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass(frozen=True)
class Achievement:
    id: str
    name: str
    emoji: str
    desc: str
    secret: bool
    test: Callable[[Profile], bool]


# --- The trophy cabinet ----------------------------------------------------
# Each predicate runs against the profile *after* a run is recorded.

ACHIEVEMENTS: list[Achievement] = [
    Achievement("first_blood", "First Blood", "🩸",
                "Update Cursor for the very first time.", False,
                lambda p: p.total_updates >= 1),
    Achievement("speedrunner", "Speedrunner", "⚡",
                "Finish an update in under 8 seconds.", False,
                lambda p: p.fastest_seconds is not None and p.fastest_seconds < 8),
    Achievement("marathon", "The Long Haul", "🐢",
                "Sit through an update that took over 2 minutes.", False,
                lambda p: p.slowest_seconds is not None and p.slowest_seconds > 120),
    Achievement("already_perfect", "Already Perfect", "✨",
                "Run the arcade only to find Cursor was already current.", False,
                lambda p: p.already_current >= 1),
    Achievement("stability_fan", "Stability Enthusiast", "🧘",
                "Find Cursor already up to date five times.", False,
                lambda p: p.already_current >= 5),
    Achievement("persistence", "Force of Habit", "🔁",
                "Open the arcade ten times. You could have aliased it.", False,
                lambda p: p.total_runs >= 10),
    Achievement("theme_park", "Theme Park", "🎨",
                "Witness three different neon themes.", False,
                lambda p: len(p.themes_seen) >= 3),
    Achievement("night_owl", "Night Owl", "🦉",
                "Update Cursor between midnight and 4am. Sleep is a setting.", False,
                lambda p: p.night_runs >= 1),
    Achievement("high_roller", "High Roller", "🎰",
                "Bank a single-run arcade score above 5000.", False,
                lambda p: p.best_score >= 5000),
    # --- Secret unlocks (hidden until earned) ---
    Achievement("konami", "↑↑↓↓←→←→BA", "🕹️",
                "Enter the Konami code. You know the one.", True,
                lambda p: p.konami_count >= 1),
    Achievement("chaos_theory", "Chaos Theory", "🌀",
                "Trigger Chaos Mode and survive the rainbow.", True,
                lambda p: p.chaos_count >= 1),
    Achievement("completionist", "Completionist", "🏆",
                "Unlock every other achievement.", True,
                lambda p: False),  # special-cased in evaluate()
]

_BY_ID = {a.id: a for a in ACHIEVEMENTS}
_NON_COMPLETIONIST = [a for a in ACHIEVEMENTS if a.id != "completionist"]


def load() -> Profile:
    path = profile_path()
    try:
        return Profile.from_dict(json.loads(path.read_text()))
    except (FileNotFoundError, json.JSONDecodeError, TypeError):
        # A corrupt save file should never stop you from updating Cursor.
        return Profile()


def save(profile: Profile) -> None:
    path = profile_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(profile.to_dict(), indent=2))
    tmp.replace(path)  # atomic-ish: glory is too precious for a half-written file


def record_run(profile: Profile, *, result: str, seconds: float, score: int,
               theme: str, hour: int, konami: bool = False,
               chaos: bool = False, version_from: str = "",
               version_to: str = "") -> list[Achievement]:
    """Fold one run's outcome into the profile and return newly unlocked trophies.

    result is one of: "updated", "current", "failed".
    """
    profile.total_runs += 1
    profile.lifetime_score += max(score, 0)
    profile.best_score = max(profile.best_score, score)

    if theme and theme not in profile.themes_seen:
        profile.themes_seen.append(theme)
    if konami:
        profile.konami_count += 1
    if chaos:
        profile.chaos_count += 1
    if 0 <= hour < 4:
        profile.night_runs += 1

    if result == "updated":
        profile.total_updates += 1
        if profile.fastest_seconds is None or seconds < profile.fastest_seconds:
            profile.fastest_seconds = seconds
        if profile.slowest_seconds is None or seconds > profile.slowest_seconds:
            profile.slowest_seconds = seconds
        profile.leaderboard.append({
            "from": version_from, "to": version_to,
            "seconds": round(seconds, 2), "score": score,
        })
        profile.leaderboard.sort(key=lambda e: e["seconds"])
        del profile.leaderboard[10:]  # top 10 fastest, the rest are forgotten
    elif result == "current":
        profile.already_current += 1
    elif result == "failed":
        profile.failures += 1

    return _evaluate(profile)


def _evaluate(profile: Profile) -> list[Achievement]:
    newly: list[Achievement] = []
    for ach in _NON_COMPLETIONIST:
        if ach.id not in profile.unlocked and ach.test(profile):
            profile.unlocked.append(ach.id)
            newly.append(ach)
    # Completionist: earned the instant everything else is done.
    if (all(a.id in profile.unlocked for a in _NON_COMPLETIONIST)
            and "completionist" not in profile.unlocked):
        profile.unlocked.append("completionist")
        newly.append(_BY_ID["completionist"])
    return newly


def visible_catalog(profile: Profile) -> list[tuple[Achievement, bool]]:
    """For display: (achievement, unlocked?). Secret + locked ones are masked."""
    out = []
    for ach in ACHIEVEMENTS:
        unlocked = ach.id in profile.unlocked
        out.append((ach, unlocked))
    return out


def demo() -> None:
    p = Profile()
    # First successful, fast update -> first_blood + speedrunner.
    got = {a.id for a in record_run(p, result="updated", seconds=4.2, score=1200,
                                    theme="synthwave", hour=14,
                                    version_from="1.0", version_to="1.1")}
    assert "first_blood" in got and "speedrunner" in got
    assert p.fastest_seconds == 4.2 and len(p.leaderboard) == 1

    # Idempotent: replaying does not re-award.
    got2 = {a.id for a in record_run(p, result="current", seconds=0, score=0,
                                     theme="matrix", hour=14)}
    assert "first_blood" not in got2
    assert "already_perfect" in got2

    # Secret unlock by konami.
    got3 = {a.id for a in record_run(p, result="current", seconds=0, score=0,
                                     theme="vaporwave", hour=2, konami=True)}
    assert "konami" in got3
    assert "night_owl" in got3      # hour 2 == nocturnal
    assert "theme_park" in got3     # 3 distinct themes now seen

    # Leaderboard keeps only the 10 fastest.
    for i in range(15):
        record_run(p, result="updated", seconds=100 - i, score=10,
                   theme="synthwave", hour=12)
    assert len(p.leaderboard) == 10
    assert p.leaderboard == sorted(p.leaderboard, key=lambda e: e["seconds"])

    # Round-trip through dict survives.
    assert Profile.from_dict(p.to_dict()).unlocked == p.unlocked

    # Corrupt-file load never raises.
    import tempfile
    bad = Path(tempfile.gettempdir()) / "cua-bad-profile.json"
    bad.write_text("{not json")
    os.environ["CURSOR_ARCADE_PROFILE"] = str(bad)
    try:
        assert isinstance(load(), Profile)
    finally:
        os.environ.pop("CURSOR_ARCADE_PROFILE", None)
        bad.unlink(missing_ok=True)

    print(f"achievements ok: {len(ACHIEVEMENTS)} trophies, "
          f"{len(p.unlocked)} unlocked in self-test")


if __name__ == "__main__":
    demo()
