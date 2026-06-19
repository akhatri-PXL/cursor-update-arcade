"""The Cursor Update Arcade Theming Subsystem (CUATS).

Yes, a button that runs one apt command ships a pluggable theme engine with
six palettes. No, we will not be apologizing for that. Each theme is a fully
specified design token set, because a single hardcoded cyan was, frankly,
beneath us.

All values are gi-free on purpose so the theme catalog can be inspected, unit
tested, and admired without a display server attached.
"""
from __future__ import annotations

from dataclasses import dataclass


def hex_to_rgb(color: str) -> tuple[float, float, float]:
    color = color.lstrip("#")
    return tuple(int(color[i : i + 2], 16) / 255 for i in (0, 2, 4))


@dataclass(frozen=True)
class Theme:
    """A neon color scheme for the most over-decorated apt wrapper alive."""

    key: str
    name: str
    tagline: str
    window: str            # outermost background
    panel: str             # card background
    panel_2: str           # raised element background
    text: str              # primary text
    muted: str             # secondary text
    primary: str           # main accent (was CYAN)
    secondary: str         # contrast accent (was PINK)
    good: str              # success (was LIME)
    warn: str              # warning (was AMBER)
    bad: str               # error (was RED)

    @property
    def accents(self) -> list[str]:
        # The four colors the orbiting arcade pixels cycle through.
        return [self.primary, self.secondary, self.good, self.warn]

    @property
    def bg_rgb(self) -> tuple[float, float, float]:
        return hex_to_rgb(self.window)


_THEMES: dict[str, Theme] = {}


def _register(theme: Theme) -> Theme:
    _THEMES[theme.key] = theme
    return theme


# --- The catalog -----------------------------------------------------------

DEFAULT = "synthwave"

_register(Theme(
    key="synthwave",
    name="Synthwave",
    tagline="The original. Sunset on a CRT.",
    window="#10121a", panel="#171a25", panel_2="#202536",
    text="#f4f7fb", muted="#aab4c4",
    primary="#38d9ff", secondary="#ff4fd8", good="#c8ff4d",
    warn="#ffd166", bad="#ff6b6b",
))

_register(Theme(
    key="matrix",
    name="Matrix",
    tagline="There is no apt-get. Only the package.",
    window="#000600", panel="#021202", panel_2="#042a04",
    text="#b9ffb9", muted="#3f9f3f",
    primary="#39ff14", secondary="#7bff5a", good="#aaffaa",
    warn="#d4ff00", bad="#ff5555",
))

_register(Theme(
    key="vaporwave",
    name="Vaporwave",
    tagline="ｕｐｄａｔｅ　ｒｅｓｐｏｎｓｉｂｌｙ",
    window="#1a1030", panel="#2a1b46", panel_2="#3b2766",
    text="#fdeff9", muted="#c8a8e0",
    primary="#ff71ce", secondary="#01cdfe", good="#05ffa1",
    warn="#fffb96", bad="#ff6f91",
))

_register(Theme(
    key="gameboy",
    name="Game Boy",
    tagline="Four shades of green is all anyone needs.",
    window="#0f380f", panel="#0f380f", panel_2="#306230",
    text="#9bbc0f", muted="#8bac0f",
    primary="#9bbc0f", secondary="#8bac0f", good="#9bbc0f",
    warn="#306230", bad="#306230",
))

_register(Theme(
    key="hotdog-stand",
    name="Hot Dog Stand",
    tagline="The cursed Windows 3.1 scheme. You asked for this.",
    window="#ff0000", panel="#ffff00", panel_2="#000000",
    text="#000000", muted="#3a3a00",
    primary="#000000", secondary="#ffffff", good="#000000",
    warn="#ffff00", bad="#ffffff",
))

_register(Theme(
    key="terminal-amber",
    name="Terminal Amber",
    tagline="For developers who miss being warm.",
    window="#1a0e00", panel="#2a1700", panel_2="#3d2200",
    text="#ffb000", muted="#a06b00",
    primary="#ffb000", secondary="#ff7b00", good="#ffd000",
    warn="#ff9000", bad="#ff4500",
))


def names() -> list[str]:
    return list(_THEMES)


def get(key: str | None) -> Theme:
    """Return a theme by key, falling back to default. Never raises."""
    if not key:
        return _THEMES[DEFAULT]
    return _THEMES.get(key.lower().strip(), _THEMES[DEFAULT])


def pick(index: int) -> Theme:
    """Deterministic theme by integer (used for 'surprise me' without RNG)."""
    keys = names()
    return _THEMES[keys[index % len(keys)]]


def demo() -> None:
    assert get(None).key == DEFAULT
    assert get("MATRIX").key == "matrix"          # case-insensitive
    assert get("does-not-exist").key == DEFAULT   # safe fallback
    assert get("  vaporwave  ").key == "vaporwave"  # whitespace tolerant
    assert len(names()) >= 6, "a serious button needs serious options"
    for key in names():
        t = get(key)
        assert len(t.accents) == 4
        for c in [t.window, t.panel, t.text, *t.accents, t.bad]:
            r, g, b = hex_to_rgb(c)
            assert 0.0 <= r <= 1.0 and 0.0 <= g <= 1.0 and 0.0 <= b <= 1.0
    assert pick(len(names())).key == pick(0).key  # wraps
    print(f"themes ok: {', '.join(names())}")


if __name__ == "__main__":
    demo()
