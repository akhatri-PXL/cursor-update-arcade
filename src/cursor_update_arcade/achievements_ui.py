"""GTK windows for the achievement system: the unlock popup and the cabinet.

This is a GTK module (imports gi) and is only ever imported by app.py, so the
headless self-test never touches it. Two ways to view your glory, modeled on
how real games do it:

  * AchievementPopup  -- the Xbox/Steam-style "Achievement Unlocked!" toast
                         window that pops, holds, and fades away on its own.
  * TrophyCabinet     -- a persistent browser of every trophy + lifetime stats
                         + leaderboard, openable any time from the main window.

Plus notify_desktop(), which fires a real freedesktop notification through the
application -- the actual "how real apps do it" path that survives even after
every Arcade window is closed.
"""
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from . import achievements

APP_ID = "com.github.aakash.cursor_update_arcade"


def notify_desktop(app, ach):
    """Send an OS desktop notification. Best-effort; silently no-ops if unsupported."""
    try:
        note = Gio.Notification.new("Achievement Unlocked!")
        note.set_body(f"{ach.emoji}  {ach.name}\n{ach.desc}")
        try:
            note.set_icon(Gio.ThemedIcon.new(APP_ID))
        except Exception:
            pass
        app.send_notification(f"cua-{ach.id}", note)
    except Exception:
        pass  # ponytail: a missing notification daemon must never break the updater


class AchievementPopup(Gtk.Window):
    """A small borderless window that pops up, holds, then fades out and dies."""

    def __init__(self, parent, theme, ach, unlocked_count, total, on_close=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.on_close = on_close
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_accept_focus(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        if parent is not None:
            self.set_transient_for(parent)
            self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        else:
            self.set_position(Gtk.WindowPosition.CENTER)

        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        card.get_style_context().add_class("popup")
        card.set_border_width(18)
        self.add(card)

        emoji = Gtk.Label(label=ach.emoji)
        emoji.get_style_context().add_class("popup-emoji")
        card.pack_start(emoji, False, False, 0)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.pack_start(text, True, True, 0)
        header = Gtk.Label(label="ACHIEVEMENT UNLOCKED", xalign=0)
        header.get_style_context().add_class("popup-title")
        name = Gtk.Label(label=ach.name, xalign=0)
        name.get_style_context().add_class("popup-name")
        desc = Gtk.Label(label=ach.desc, xalign=0)
        desc.get_style_context().add_class("popup-desc")
        desc.set_line_wrap(True)
        desc.set_max_width_chars(34)
        progress = Gtk.Label(label=f"{unlocked_count}/{total} trophies", xalign=0)
        progress.get_style_context().add_class("popup-progress")
        for w in (header, name, desc, progress):
            text.pack_start(w, False, False, 0)

        self.show_all()

        # Fade in -> hold -> fade out -> destroy. Deterministic even if the
        # compositor ignores opacity (the counter still runs and we destroy).
        self._opacity = 0.0
        self.set_opacity(0.0)
        GLib.timeout_add(16, self._fade_in)

    def _fade_in(self):
        self._opacity = min(self._opacity + 0.12, 1.0)
        self.set_opacity(self._opacity)
        if self._opacity < 1.0:
            return True
        GLib.timeout_add(3200, self._start_fade_out)
        return False

    def _start_fade_out(self):
        GLib.timeout_add(16, self._fade_out)
        return False

    def _fade_out(self):
        self._opacity = max(self._opacity - 0.10, 0.0)
        self.set_opacity(self._opacity)
        if self._opacity > 0.0:
            return True
        self.destroy()
        if self.on_close:
            self.on_close()
        return False


class TrophyCabinet(Gtk.Window):
    """A browsable cabinet of every trophy, lifetime stats, and the leaderboard.

    Loads a fresh profile each time it opens so it always reflects reality.
    """

    def __init__(self, parent, theme):
        super().__init__(title="Trophy Cabinet")
        self.set_default_size(560, 720)
        if parent is not None:
            self.set_transient_for(parent)
        profile = achievements.load()
        total = len(achievements.ACHIEVEMENTS)
        unlocked = len(profile.unlocked)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_border_width(20)
        self.add(outer)

        heading = Gtk.Label(xalign=0)
        heading.get_style_context().add_class("cabinet-title")
        heading.set_markup(f"🏆  Trophy Cabinet  <span size='small'>({unlocked}/{total})</span>")
        outer.pack_start(heading, False, False, 0)

        stats = Gtk.Label(xalign=0)
        stats.get_style_context().add_class("cabinet-stats")
        fastest = (f"{profile.fastest_seconds:.2f}s"
                   if profile.fastest_seconds is not None else "—")
        stats.set_text(
            f"Runs: {profile.total_runs}    Updates: {profile.total_updates}    "
            f"Already current: {profile.already_current}\n"
            f"Fastest update: {fastest}    Best score: {profile.best_score}    "
            f"Lifetime score: {profile.lifetime_score}")
        outer.pack_start(stats, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        outer.pack_start(scroller, True, True, 0)
        listbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroller.add(listbox)

        for ach, is_unlocked in achievements.visible_catalog(profile):
            listbox.pack_start(self._trophy_row(ach, is_unlocked), False, False, 0)

        if profile.leaderboard:
            lb_title = Gtk.Label(label="Fastest updates", xalign=0)
            lb_title.get_style_context().add_class("cabinet-section")
            outer.pack_start(lb_title, False, False, 0)
            for i, e in enumerate(profile.leaderboard[:5], 1):
                row = Gtk.Label(
                    label=f"  {i}.  {e['seconds']:>6.2f}s   "
                          f"{e.get('from', '?')} → {e.get('to', '?')}",
                    xalign=0)
                row.get_style_context().add_class("cabinet-mono")
                outer.pack_start(row, False, False, 0)

        path_label = Gtk.Label(
            label=f"Saved at {achievements.profile_path()}", xalign=0)
        path_label.get_style_context().add_class("cabinet-path")
        path_label.set_selectable(True)
        outer.pack_start(path_label, False, False, 0)

        close = Gtk.Button(label="Close")
        close.get_style_context().add_class("close-button")
        close.connect("clicked", lambda *_: self.destroy())
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        bar.pack_start(Gtk.Label(), True, True, 0)
        bar.pack_start(close, False, False, 0)
        outer.pack_start(bar, False, False, 0)

        self.show_all()

    def _trophy_row(self, ach, is_unlocked):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.get_style_context().add_class("panel")
        row.set_border_width(10)

        secret_locked = ach.secret and not is_unlocked
        emoji = Gtk.Label(label=ach.emoji if is_unlocked else "🔒")
        emoji.get_style_context().add_class("trophy-emoji")
        row.pack_start(emoji, False, False, 0)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        row.pack_start(text, True, True, 0)
        name = Gtk.Label(label="???" if secret_locked else ach.name, xalign=0)
        desc = Gtk.Label(
            label="Secret achievement — keep playing." if secret_locked else ach.desc,
            xalign=0)
        name.get_style_context().add_class(
            "trophy-name" if is_unlocked else "trophy-name-locked")
        desc.get_style_context().add_class("trophy-desc")
        desc.set_line_wrap(True)
        text.pack_start(name, False, False, 0)
        text.pack_start(desc, False, False, 0)
        return row


# CSS for both windows. Appended to the app-wide provider in app.py so these
# classes resolve everywhere (popups are separate toplevels).
def css(theme):
    t = theme
    return f"""
    .popup {{
      background: {t.panel_2};
      border-radius: 14px;
      border: 2px solid {t.good};
    }}
    .popup-emoji {{ font-size: 38px; }}
    .popup-title {{ color: {t.good}; font-size: 10px; font-weight: 800; letter-spacing: 2px; }}
    .popup-name {{ color: {t.text}; font-size: 18px; font-weight: 800; }}
    .popup-desc {{ color: {t.muted}; font-size: 11px; }}
    .popup-progress {{ color: {t.primary}; font-size: 10px; font-weight: 700; }}
    .cabinet-title {{ color: {t.text}; font-size: 24px; font-weight: 800; }}
    .cabinet-stats {{ color: {t.muted}; font-size: 12px; }}
    .cabinet-section {{ color: {t.primary}; font-size: 14px; font-weight: 800; }}
    .cabinet-mono {{ color: {t.text}; font-family: "JetBrains Mono", monospace; font-size: 11px; }}
    .cabinet-path {{ color: {t.muted}; font-size: 9px; font-family: monospace; }}
    .trophy-emoji {{ font-size: 24px; }}
    .trophy-name {{ color: {t.good}; font-size: 14px; font-weight: 800; }}
    .trophy-name-locked {{ color: {t.muted}; font-size: 14px; font-weight: 800; }}
    .trophy-desc {{ color: {t.muted}; font-size: 11px; }}
    """
