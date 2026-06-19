"""Command-line front door. Deliberately gi-free.

Everything you can do without a window (inspecting themes, reading your hall
of fame, running diagnostics, printing an absurd version banner) happens here
with zero GTK imported. Only when you actually want the neon do we reach for
the GUI module. This is the one genuinely responsible decision in the repo.
"""
from __future__ import annotations

import argparse
import sys

from . import __version__, achievements, themes

DIFFICULTIES = ("tourist", "normal", "nightmare")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cursor-update-arcade",
        description="Update one (1) apt package with the maximum possible ceremony.",
        epilog="Reminder: `sudo apt install --only-upgrade cursor` also works. "
               "It just doesn't have a leaderboard.",
    )
    p.add_argument("--dry-run", action="store_true",
                   help="Open the GUI but skip privileged APT commands.")
    p.add_argument("--theme", choices=themes.names(), metavar="THEME",
                   help=f"Neon palette. One of: {', '.join(themes.names())}.")
    p.add_argument("--surprise-me", action="store_true",
                   help="Pick a theme for you. Lives on the edge.")
    p.add_argument("--difficulty", choices=DIFFICULTIES, default="normal",
                   help="Cosmetic. Affects nothing real. nightmare is just faster pixels.")
    p.add_argument("--chaos", action="store_true",
                   help="Start in Chaos Mode. Skips the Konami code. No judgement.")
    p.add_argument("--no-fun", action="store_true",
                   help="Disable animations, score, achievements, and joy. Why.")
    # Inspection commands that need no display:
    p.add_argument("--list-themes", action="store_true",
                   help="Print the theme catalog and exit.")
    p.add_argument("--hall-of-fame", action="store_true",
                   help="Print your achievements and high scores and exit.")
    p.add_argument("--self-test", action="store_true",
                   help="Run the Power-On Self Test (no display needed) and exit.")
    p.add_argument("--version", action="store_true",
                   help="Print a comically detailed version banner and exit.")
    return p


def _print_version() -> None:
    print(f"Cursor Update Arcade v{__version__}")
    print("  build:        artisanal, hand-rolled, free-range")
    print("  packages managed in one lifetime: 1")
    print(f"  themes available: {len(themes.names())}")
    print(f"  achievements: {len(achievements.ACHIEVEMENTS)}")
    print("  lines of apt actually run: 2")
    print("  regrets: 0")


def _print_themes() -> None:
    print("Available themes:\n")
    for key in themes.names():
        t = themes.get(key)
        marker = "  (default)" if key == themes.DEFAULT else ""
        print(f"  {t.key:<16}{marker}")
        print(f"      {t.name} — {t.tagline}")
    print("\nUse with: cursor-update-arcade --theme <name>")


def _print_hall_of_fame() -> None:
    p = achievements.load()
    print("===== HALL OF FAME =====\n")
    print(f"  Runs:              {p.total_runs}")
    print(f"  Updates landed:    {p.total_updates}")
    print(f"  Already current:   {p.already_current}")
    print(f"  Failures survived: {p.failures}")
    if p.fastest_seconds is not None:
        print(f"  Fastest update:    {p.fastest_seconds:.2f}s")
    print(f"  Best score:        {p.best_score}")
    print(f"  Lifetime score:    {p.lifetime_score}")
    print()
    print(f"  Trophies: {len(p.unlocked)}/{len(achievements.ACHIEVEMENTS)}")
    for ach, unlocked in achievements.visible_catalog(p):
        if unlocked:
            print(f"    {ach.emoji}  {ach.name} — {ach.desc}")
        elif ach.secret:
            print(f"    🔒  ??? — (secret achievement)")
        else:
            print(f"    🔒  {ach.name} — {ach.desc}")
    if p.leaderboard:
        print("\n  Fastest updates:")
        for i, e in enumerate(p.leaderboard[:5], 1):
            print(f"    {i}. {e['seconds']:>6.2f}s  {e.get('from','?')} -> {e.get('to','?')}")
    print("\n  (Profile lives at: " + str(achievements.profile_path()) + ")")


def main(argv=None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)

    # Display-free commands first — these never import GTK.
    if args.version:
        _print_version()
        return 0
    if args.list_themes:
        _print_themes()
        return 0
    if args.hall_of_fame:
        _print_hall_of_fame()
        return 0
    if args.self_test:
        from . import diagnostics
        return diagnostics.run()

    # Otherwise: summon the neon. GTK is imported lazily, here and nowhere else.
    theme_key = args.theme
    if args.surprise_me and not theme_key:
        # Deterministic-ish surprise without RNG: rotate by total run count.
        theme_key = themes.pick(achievements.load().total_runs).key

    from .app import launch
    return launch(
        dry_run=args.dry_run,
        theme_key=theme_key,
        difficulty=args.difficulty,
        chaos=args.chaos,
        no_fun=args.no_fun,
    )


if __name__ == "__main__":
    raise SystemExit(main())
