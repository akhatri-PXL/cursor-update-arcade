"""Flavor text. A staggering amount of it, for a task with two real steps.

Nothing in here is load-bearing. Everything in here is the entire point.
gi-free so the writers' room can be tested without summoning a window.
"""
from __future__ import annotations

# Loading lines, grouped by the phase of the deeply trivial operation we are
# narrating with the gravity of a moon landing.
STATUS_BY_PHASE: dict[str, list[str]] = {
    "boot": [
        "Warming up the package thrusters",
        "Spinning the neon up to operating RPM",
        "Calibrating enthusiasm to socially acceptable levels",
        "Pretending this needed a GUI",
        "Loading 1.2 MB of vibes",
        "Convincing GTK that this is important",
    ],
    "refresh": [
        "Asking APT what the future looks like",
        "Negotiating with mirrors in distant lands",
        "Downloading the concept of a newer Cursor",
        "Refreshing metadata like it owes us money",
        "Politely interrogating downloads.cursor.com",
    ],
    "compare": [
        "Comparing two very small numbers",
        "Holding the version strings up to the light",
        "Running dpkg through its feelings",
        "Determining whether progress has occurred",
        "Subtracting one integer from another, dramatically",
    ],
    "upgrade": [
        "Carefully not touching the rest of Ubuntu",
        "Escorting fresh Cursor bits to their seats",
        "Unzipping the future",
        "Applying the patch with surgical theatrics",
        "Telling apt to hurry, it ignores us",
    ],
    "idle": [
        "Polishing the launch button",
        "Listening for fresh Cursor bits",
        "Aligning the orbiting pixels",
        "Keeping the rest of Ubuntu untouched",
        "Maintaining a respectable frame rate",
    ],
}

# Shown one-at-a-time in the footer, fortune-cookie style.
FORTUNES: list[str] = [
    "The best update is the one you didn't have to type twice.",
    "Somewhere, a sysadmin is updating this from a terminal in 0.4 seconds.",
    "An apt command in a GUI is still an apt command. Namaste.",
    "Premature optimization is the root of all evil. This app is the bloom.",
    "You could have aliased this. You chose spectacle.",
    "Real engineers ship the boring command. Legends wrap it in neon.",
    "It works on my machine, and now it works on yours, with confetti.",
    "Every great tool started as a script someone refused to type again.",
    "The lights are decorative. The package operation is not.",
    "YAGNI. And yet, here we both are.",
    "If it ain't broke, add a particle system.",
    "Move fast and update one specific package.",
]

# When an update is available, we frame the outdated package as a JRPG boss.
BOSS_TAGLINES: list[str] = [
    "It has been lurking in your sources.list.",
    "Its changelog is unreadable. Its hitbox is generous.",
    "It wants nothing more than to remain version-locked.",
    "Defeating it grants EXP and approximately zero real benefit.",
    "It is weak to '--only-upgrade'. Most things are.",
]

# Telemetry gag: we 'transmit' to /dev/null and brag about the privacy.
TELEMETRY_LINES: list[str] = [
    "Transmitting 0 bytes of anonymous joy to /dev/null",
    "Privacy report: we collected nothing, beautifully",
    "Uploading your high score to a server that does not exist",
    "Syncing achievements with the void (the void is offline)",
]


def _cycle(pool: list[str], tick: int) -> str:
    """Deterministic pick — index by tick, no RNG (so tests are stable)."""
    return pool[tick % len(pool)]


def status_for(phase: str, tick: int) -> str:
    return _cycle(STATUS_BY_PHASE.get(phase, STATUS_BY_PHASE["idle"]), tick)


def fortune(tick: int) -> str:
    return _cycle(FORTUNES, tick)


def boss_tagline(tick: int) -> str:
    return _cycle(BOSS_TAGLINES, tick)


def telemetry(tick: int) -> str:
    return _cycle(TELEMETRY_LINES, tick)


def demo() -> None:
    assert status_for("refresh", 0) in STATUS_BY_PHASE["refresh"]
    assert status_for("unknown-phase", 3) in STATUS_BY_PHASE["idle"]  # fallback
    # Stable: same tick -> same line.
    assert fortune(5) == fortune(5)
    # Cycles cleanly through the whole pool.
    assert {fortune(i) for i in range(len(FORTUNES))} == set(FORTUNES)
    assert boss_tagline(0) and telemetry(99)
    print(f"flavor ok: {sum(len(v) for v in STATUS_BY_PHASE.values())} status lines, "
          f"{len(FORTUNES)} fortunes")


if __name__ == "__main__":
    demo()
