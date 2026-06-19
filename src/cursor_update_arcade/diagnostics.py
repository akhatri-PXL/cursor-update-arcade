"""Power-On Self Test for an apt wrapper, because of course it has one.

Runs every gi-free subsystem's assertions and prints a deeply unnecessary
BIOS-style boot report. Exits non-zero if any subsystem's invariants break,
so this doubles as the project's actual test suite. No display required.
"""
from __future__ import annotations

from . import achievements, flavor, themes

_BANNER = r"""
   ____ _   _   _    _____   ____   ___  ____ _____
  / ___| | | | / \  |_   _| |  _ \ / _ \/ ___|_   _|
 | |   | | | |/ _ \   | |   | |_) | | | \___ \ | |
 | |___| |_| / ___ \  | |   |  __/| |_| |___) || |
  \____|\___/_/   \_\ |_|   |_|    \___/|____/ |_|
  Cursor Update Arcade  -  Power-On Self Test
"""


def run() -> int:
    print(_BANNER)
    checks = [
        ("Theming Subsystem (CUATS)", themes.demo),
        ("Flavor / Writers' Room", flavor.demo),
        ("Achievement + Leaderboard Engine", achievements.demo),
    ]
    failures = 0
    for name, check in checks:
        try:
            print(f"  [....] {name}")
            check()
            print(f"  [ OK ] {name}")
        except AssertionError as exc:
            failures += 1
            print(f"  [FAIL] {name}: {exc}")
    print()
    if failures:
        print(f"POST FAILED: {failures} subsystem(s) unwell. Do not ship the neon.")
        return 1
    print("POST PASSED. All non-essential systems nominal. The button is ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
