#!/usr/bin/env python3
"""The neon. The orbiting pixels. The confetti cannon. The actual apt command.

This module is the only one that imports GTK, and it is imported lazily by
entry.py exactly when a window is wanted — so `--self-test`, `--version`,
`--list-themes`, and `--hall-of-fame` all work on a headless box.

The package operation remains two boring apt commands. Everything around it
is a video game.
"""
import colorsys
import math
import subprocess
import threading
import time
from importlib import resources

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import achievements, achievements_ui, flavor, themes  # noqa: E402

APP_ID = "com.github.aakash.cursor_update_arcade"
APP_NAME = "Cursor Update Arcade"
PACKAGE_NAME = "cursor"
REPO_MARKER = "downloads.cursor.com/aptrepo"

# Konami code: ↑ ↑ ↓ ↓ ← → ← → B A
KONAMI = (
    Gdk.KEY_Up, Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Down,
    Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Left, Gdk.KEY_Right,
    Gdk.KEY_b, Gdk.KEY_a,
)

# Cosmetic difficulty -> animation speed multiplier. Affects pixels, not apt.
DIFFICULTY_SPEED = {"tourist": 0.6, "normal": 1.0, "nightmare": 1.8}


def asset_path(name):
    return str(resources.files("cursor_update_arcade").joinpath("assets", name))


class CursorUpdaterApp(Gtk.Application):
    def __init__(self, theme, **window_kwargs):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.window = None
        self.theme = theme
        self.window_kwargs = window_kwargs

    def do_startup(self):
        Gtk.Application.do_startup(self)
        Gtk.Window.set_default_icon_from_file(asset_path("cursor-update-arcade.svg"))
        t = self.theme
        css = f"""
        window {{ background: {t.window}; }}
        .panel {{ background: {t.panel}; border-radius: 12px; }}
        .title {{ color: {t.text}; font-size: 31px; font-weight: 800; }}
        .status {{ color: {t.primary}; font-size: 13px; font-weight: 700; }}
        .fortune {{ color: {t.muted}; font-size: 11px; font-style: italic; }}
        .toast {{
          background: {t.panel_2}; color: {t.good};
          border-radius: 10px; padding: 8px 16px; font-weight: 800;
        }}
        .version {{
          color: {t.muted}; font-family: "JetBrains Mono", monospace; font-size: 10px;
        }}
        .close-button {{
          background: {t.panel_2}; color: {t.text}; border: 0;
          border-radius: 8px; padding: 10px 18px; font-weight: 700;
        }}
        .close-button:hover {{ background: {t.panel_2}; opacity: 0.85; }}
        progressbar trough {{
          background: {t.panel_2}; border-radius: 999px; min-height: 10px;
        }}
        progressbar progress {{
          background: linear-gradient(90deg, {t.primary}, {t.secondary});
          border-radius: 999px; min-height: 10px;
        }}
        textview, textview text {{
          background: {t.window}; color: {t.text};
          font-family: "JetBrains Mono", monospace; font-size: 10px;
        }}
        """
        provider = Gtk.CssProvider()
        css += achievements_ui.css(self.theme)  # popup + cabinet styles, same screen-wide provider
        provider.load_from_data(css.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def do_activate(self):
        if self.window is None:
            self.window = CursorUpdaterWindow(self, self.theme, **self.window_kwargs)
        self.window.present()


class CursorUpdaterWindow(Gtk.ApplicationWindow):
    def __init__(self, app, theme, *, dry_run=False, difficulty="normal",
                 chaos=False, no_fun=False):
        super().__init__(application=app, title=APP_NAME)
        self.set_default_size(1040, 800)
        self.set_size_request(920, 680)
        self.set_icon_from_file(asset_path("cursor-update-arcade.svg"))

        self.theme = theme
        self.dry_run = dry_run
        self.no_fun = no_fun
        self.speed = DIFFICULTY_SPEED.get(difficulty, 1.0)
        self.start_time = time.time()
        self.worker_done = False

        # Arcade state.
        self.score = 0
        self.combo = 1
        self.confetti = []
        self.chaos = bool(chaos)
        self.konami_used = bool(chaos)  # starting in chaos is its own confession
        self._konami_progress = 0
        self._toast_queue = []
        self._toast_active = False
        self._popup_queue = []
        self._popup_active = False
        # Snapshot of past glory, loaded once so we can greet returning players.
        self._start_profile = achievements.load()

        self._build_ui()
        self.connect("key-press-event", self._on_key)

        GLib.timeout_add(33, self._animate)
        GLib.timeout_add(85, self._pulse_progress)
        if not self.no_fun:
            GLib.timeout_add(6000, self._rotate_fortune)
            if self.chaos:
                self._enter_chaos(announce=False)
        threading.Thread(target=self._run_update, daemon=True).start()

    # --- UI ----------------------------------------------------------------
    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_border_width(28)
        self.add(root)

        title = Gtk.Label(label="Cursor Update Arcade", xalign=0)
        title.get_style_context().add_class("title")
        root.pack_start(title, False, False, 0)

        self.status_label = Gtk.Label(label="Inserting coin...", xalign=0)
        self.status_label.get_style_context().add_class("status")
        root.pack_start(self.status_label, False, False, 0)

        # Toast (achievement popups). Hidden until something is unlocked.
        self.toast_label = Gtk.Label(label="", xalign=0)
        self.toast_label.get_style_context().add_class("toast")
        self.toast_label.set_no_show_all(True)
        root.pack_start(self.toast_label, False, False, 0)

        if not self.no_fun:
            self.canvas = Gtk.DrawingArea()
            self.canvas.set_size_request(-1, 180)
            self.canvas.connect("draw", self._draw_arcade)
            root.pack_start(self.canvas, False, False, 0)
        else:
            self.canvas = None

        meter = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        meter.get_style_context().add_class("panel")
        meter.set_border_width(14)
        root.pack_start(meter, False, False, 0)
        self.version_label = Gtk.Label(
            label="Installed: checking    Candidate: checking", xalign=0)
        self.version_label.get_style_context().add_class("version")
        meter.pack_start(self.version_label, False, False, 0)
        self.progress = Gtk.ProgressBar()
        meter.pack_start(self.progress, True, True, 0)

        log_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        log_panel.get_style_context().add_class("panel")
        log_panel.set_border_width(12)
        root.pack_start(log_panel, True, True, 0)
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        log_panel.pack_start(scroller, True, True, 0)
        self.log = Gtk.TextView()
        self.log.set_editable(False)
        self.log.set_cursor_visible(False)
        self.log.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.log.modify_font(Pango.FontDescription("JetBrains Mono 10"))
        self.buffer = self.log.get_buffer()
        t = self.theme
        self.tags = {
            "info": self.buffer.create_tag("info", foreground=t.text),
            "ok": self.buffer.create_tag("ok", foreground=t.good),
            "warn": self.buffer.create_tag("warn", foreground=t.warn),
            "error": self.buffer.create_tag("error", foreground=t.bad),
            "step": self.buffer.create_tag("step", foreground=t.primary),
            "boss": self.buffer.create_tag("boss", foreground=t.secondary),
        }
        scroller.add(self.log)

        self.fortune_label = Gtk.Label(label=flavor.fortune(0), xalign=0)
        self.fortune_label.get_style_context().add_class("fortune")
        root.pack_start(self.fortune_label, False, False, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        root.pack_start(footer, False, False, 0)
        self.trophy_button = Gtk.Button(label="🏆 Achievements")
        self.trophy_button.get_style_context().add_class("close-button")
        self.trophy_button.connect("clicked", self._open_cabinet)
        footer.pack_start(self.trophy_button, False, False, 0)
        footer.pack_start(Gtk.Label(), True, True, 0)
        self.close_button = Gtk.Button(label="Close when done")
        self.close_button.set_sensitive(False)
        self.close_button.get_style_context().add_class("close-button")
        self.close_button.connect("clicked", lambda *_: self.close())
        footer.pack_start(self.close_button, False, False, 0)

        self.show_all()

    # --- Input / easter eggs ----------------------------------------------
    def _on_key(self, _widget, event):
        if self.no_fun:
            return False
        expected = KONAMI[self._konami_progress]
        if event.keyval == expected:
            self._konami_progress += 1
            if self._konami_progress == len(KONAMI):
                self._konami_progress = 0
                self._enter_chaos(announce=True)
        else:
            # Allow a fresh start if they just pressed the first key.
            self._konami_progress = 1 if event.keyval == KONAMI[0] else 0
        return False

    def _enter_chaos(self, announce=True):
        self.chaos = True
        self.konami_used = True
        if announce:
            self._emit_log("", "info")
            self._emit_log("!!! CHAOS MODE ENGAGED !!!", "boss")
            self._emit_log("The package operation remains exactly as safe and boring "
                           "as before. The pixels, however, are free now.", "warn")
            self._spawn_confetti(160)
            self._queue_toast("🕹️ Konami code accepted — CHAOS MODE")

    # --- Animation ---------------------------------------------------------
    def _animate(self):
        if self.canvas is not None:
            self.canvas.queue_draw()
        if not self.worker_done:
            elapsed = (time.time() - self.start_time) * self.speed
            tick = int(elapsed / 2)
            phase = getattr(self, "_phase", "boot")
            message = flavor.status_for(phase, tick)
            dots = "." * ((int(elapsed * 2) % 3) + 1)
            self.status_label.set_text(f"{message}{dots}")
        self._step_confetti(0.033 * self.speed)
        if self.chaos and not self.worker_done:
            # In chaos, keep a gentle drizzle of confetti going.
            if int(time.time() * 6) % 3 == 0:
                self._spawn_confetti(6)
        return True

    def _pulse_progress(self):
        if not self.worker_done:
            self.progress.pulse()
            return True
        return False

    def _rotate_fortune(self):
        if self.worker_done:
            return False
        self.fortune_label.set_text(flavor.fortune(int(time.time() / 6)))
        return True

    # --- Confetti ----------------------------------------------------------
    def _spawn_confetti(self, count):
        if self.no_fun or self.canvas is None:
            return
        w = self.canvas.get_allocated_width() or 900
        accents = [themes.hex_to_rgb(c) for c in self.theme.accents]
        for i in range(count):
            angle = (i / max(count, 1)) * math.tau
            speed = 120 + (i % 7) * 35
            self.confetti.append({
                "x": w / 2, "y": 90,
                "vx": math.cos(angle) * speed,
                "vy": math.sin(angle) * speed - 90,
                "color": accents[i % len(accents)],
                "size": 2.5 + (i % 4),
                "life": 1.4 + (i % 5) * 0.2,
            })
        del self.confetti[600:]  # ponytail: hard cap; nobody needs 600 bits of paper

    def _step_confetti(self, dt):
        if not self.confetti:
            return
        alive = []
        for p in self.confetti:
            p["vy"] += 420 * dt           # gravity
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["life"] -= dt
            if p["life"] > 0:
                alive.append(p)
        self.confetti = alive

    def _chaos_rgb(self, base_index, elapsed):
        hue = (elapsed * 0.25 + base_index * 0.13) % 1.0
        return colorsys.hsv_to_rgb(hue, 0.85, 1.0)

    def _draw_arcade(self, area, cr):
        width = area.get_allocated_width()
        height = area.get_allocated_height()
        elapsed = (time.time() - self.start_time) * self.speed
        cx, cy = width / 2, height / 2 + 6

        cr.set_source_rgb(*self.theme.bg_rgb)
        cr.paint()

        accents = [themes.hex_to_rgb(c) for c in self.theme.accents]
        for index in range(42):
            x = (index * 97 + elapsed * 48) % (width + 80) - 40
            y = 18 + ((index * 31) % max(height - 34, 1))
            radius = 1.8 + ((index % 4) * 0.65)
            color = self._chaos_rgb(index, elapsed) if self.chaos else accents[index % 4]
            cr.set_source_rgb(*color)
            cr.arc(x, y, radius, 0, math.tau)
            cr.fill()

        primary = self._chaos_rgb(0, elapsed) if self.chaos else accents[0]
        secondary = self._chaos_rgb(3, elapsed) if self.chaos else accents[1]

        cr.set_line_width(2)
        ring_radius = 50 + math.sin(elapsed * 2.1) * 4
        cr.set_source_rgba(*primary, 0.9)
        cr.arc(cx, cy, ring_radius, 0, math.tau)
        cr.stroke()
        cr.set_source_rgba(*secondary, 0.7)
        cr.arc(cx, cy, ring_radius + 14, 0, math.tau)
        cr.stroke()

        for index in range(3):
            color = self._chaos_rgb(index * 2, elapsed) if self.chaos else accents[index]
            angle = elapsed * (1.6 + index * 0.35) + index * 2.1
            radius = 56 + index * 16
            x = cx + math.cos(angle) * radius
            y = cy + math.sin(angle) * radius * 0.42
            cr.set_source_rgb(*color)
            cr.arc(x, y, 8, 0, math.tau)
            cr.fill()

        # Lightning bolt.
        bolt_y = cy + math.sin(elapsed * 5) * 3
        points = [
            (cx - 18, bolt_y - 42), (cx + 20, bolt_y), (cx + 2, bolt_y),
            (cx + 20, bolt_y + 42), (cx - 24, bolt_y - 5), (cx - 3, bolt_y - 5),
        ]
        cr.move_to(*points[0])
        for point in points[1:]:
            cr.line_to(*point)
        cr.close_path()
        cr.set_source_rgb(*themes.hex_to_rgb(self.theme.text))
        cr.fill_preserve()
        cr.set_source_rgb(*primary)
        cr.set_line_width(2)
        cr.stroke()

        # Confetti on top.
        for p in self.confetti:
            cr.set_source_rgba(*p["color"], max(min(p["life"], 1.0), 0.0))
            cr.rectangle(p["x"], p["y"], p["size"], p["size"])
            cr.fill()

        # Scorecard, top-right, in glorious monospace.
        cr.select_font_face("monospace", 0, 1)
        cr.set_font_size(15)
        cr.set_source_rgb(*accents[0])
        score_text = f"SCORE {self.score:07d}"
        # text_extents returns a 6-tuple on old pycairo, an object on new; unpack works on both.
        _, _, score_w, _, _, _ = cr.text_extents(score_text)
        cr.move_to(width - score_w - 10, 24)
        cr.show_text(score_text)
        if self.combo > 1:
            cr.set_source_rgb(*accents[1])
            combo_text = f"COMBO x{self.combo}"
            _, _, combo_w, _, _, _ = cr.text_extents(combo_text)
            cr.move_to(width - combo_w - 10, 44)
            cr.show_text(combo_text)
        return False

    # --- Toasts ------------------------------------------------------------
    def _queue_toast(self, text):
        if self.no_fun:
            return
        self._toast_queue.append(text)
        if not self._toast_active:
            self._show_next_toast()

    def _show_next_toast(self):
        if not self._toast_queue:
            self._toast_active = False
            self.toast_label.hide()
            return
        self._toast_active = True
        self.toast_label.set_text(self._toast_queue.pop(0))
        self.toast_label.show()
        GLib.timeout_add(2800, self._show_next_toast)
        return False

    # --- Achievement celebration + cabinet ---------------------------------
    def _open_cabinet(self, *_):
        # Fresh load each open so it always reflects the latest profile on disk.
        achievements_ui.TrophyCabinet(self, self.theme)

    def _celebrate(self, ach, unlocked_count, total):
        """Pop a window, fire a desktop notification — the real-app treatment."""
        achievements_ui.notify_desktop(self.get_application(), ach)
        self._popup_queue.append((ach, unlocked_count, total))
        if not self._popup_active:
            self._show_next_popup()

    def _show_next_popup(self):
        if not self._popup_queue:
            self._popup_active = False
            return
        self._popup_active = True
        ach, unlocked_count, total = self._popup_queue.pop(0)
        achievements_ui.AchievementPopup(
            self, self.theme, ach, unlocked_count, total,
            on_close=self._show_next_popup)

    # --- Log / versions ----------------------------------------------------
    def _append_log(self, text, tag="info"):
        end = self.buffer.get_end_iter()
        self.buffer.insert_with_tags(end, text + "\n", self.tags[tag])
        mark = self.buffer.create_mark(None, self.buffer.get_end_iter(), False)
        self.log.scroll_mark_onscreen(mark)
        # Award arcade points for every line of real output. This is fine.
        if not self.no_fun and not self.worker_done and text.strip():
            self.score += 7 * self.combo
            self.combo = min(self.combo + 1, 99)
        return False

    def _set_versions(self, installed, candidate):
        self.version_label.set_text(f"Installed: {installed}    Candidate: {candidate}")
        return False

    def _finish(self, failed, message):
        self.worker_done = True
        self.progress.set_fraction(0 if failed else 1)
        self.status_label.set_text(message)
        rgba = Gdk.RGBA()
        rgba.parse(self.theme.bad if failed else self.theme.good)
        self.status_label.override_color(Gtk.StateFlags.NORMAL, rgba)
        self.close_button.set_sensitive(True)
        self.close_button.set_label("Close")
        return False

    def _emit_log(self, text, tag="info"):
        GLib.idle_add(self._append_log, text, tag)

    def _set_phase(self, phase):
        self._phase = phase

    # --- Subprocess plumbing (UNCHANGED apt behavior) ----------------------
    def _run_command(self, command, step_name, privileged=False):
        display_command = " ".join(command)
        if privileged:
            command = ["pkexec", *command]
            display_command = "pkexec " + display_command
        self._emit_log(f"$ {display_command}", "step")
        if self.dry_run and privileged:
            self._emit_log("Dry run: skipped privileged command.", "warn")
            return
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1)
        assert process.stdout is not None
        for line in process.stdout:
            self._emit_log(line.rstrip(), "info")
        return_code = process.wait()
        if return_code != 0:
            raise RuntimeError(f"{step_name} failed with exit code {return_code}")

    def _capture(self, command):
        return subprocess.check_output(command, text=True, stderr=subprocess.DEVNULL).strip()

    def _is_installed(self):
        result = subprocess.run(
            ["dpkg-query", "-W", "-f=${db:Status-Abbrev}", PACKAGE_NAME],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False)
        return result.returncode == 0 and result.stdout.startswith("ii")

    def _installed_version(self):
        return self._capture(["dpkg-query", "-W", "-f=${Version}", PACKAGE_NAME])

    def _candidate_version(self):
        policy = self._capture(["apt-cache", "policy", PACKAGE_NAME])
        for line in policy.splitlines():
            stripped = line.strip()
            if stripped.startswith("Candidate:"):
                return stripped.split(":", 1)[1].strip(), policy
        return "", policy

    def _version_is_newer(self, candidate, installed):
        result = subprocess.run(
            ["dpkg", "--compare-versions", candidate, "gt", installed], check=False)
        return result.returncode == 0

    # --- The actual quest --------------------------------------------------
    def _run_update(self):
        self.combo = 1
        outcome = "failed"
        version_from = version_to = ""
        try:
            self._set_phase("boot")
            self._emit_log("Cursor Update Arcade is online.", "ok")
            self._emit_log("This upgrades only the APT package named 'cursor'.", "info")
            prof = self._start_profile
            total = len(achievements.ACHIEVEMENTS)
            if prof.total_runs:
                self._emit_log(
                    f"Welcome back. Career: {prof.total_runs} runs, "
                    f"{prof.total_updates} updates, {len(prof.unlocked)}/{total} trophies. "
                    f"Click 🏆 Achievements to review.", "step")
            else:
                self._emit_log(
                    f"First boot. {total} trophies await. Click 🏆 Achievements anytime.", "step")
            self._emit_log(flavor.telemetry(0) + " (privacy: flawless)", "warn")
            self._emit_log("A system authentication prompt may appear for APT.", "warn")
            if self.dry_run:
                self._emit_log("Dry run mode is enabled. No privileged command will run.", "warn")
            self._emit_log("", "info")

            self._set_phase("refresh")
            self._run_command(["apt-get", "update"], "APT metadata refresh", privileged=True)

            if not self._is_installed():
                raise RuntimeError("Cursor is not installed as an APT package named 'cursor'.")

            self._set_phase("compare")
            installed = version_from = self._installed_version()
            candidate, policy = self._candidate_version()
            if not candidate or candidate == "(none)":
                raise RuntimeError("No Cursor candidate version is available from APT.")
            if REPO_MARKER not in policy:
                raise RuntimeError(
                    "Cursor's official APT repository was not found in package policy output.")

            GLib.idle_add(self._set_versions, installed, candidate)
            self._emit_log("", "info")
            self._emit_log(f"Installed version: {installed}", "info")
            self._emit_log(f"Candidate version: {candidate}", "info")

            if not self._version_is_newer(candidate, installed):
                self._emit_log("Cursor is already up to date.", "ok")
                outcome = "current"
                GLib.idle_add(self._spawn_confetti, 40)
                GLib.idle_add(self._finish, False, "Already up to date")
                return

            # A wild boss appears.
            self._set_phase("upgrade")
            self._emit_log("", "info")
            self._emit_log(f"⚔  A wild OUTDATED CURSOR (v{installed}) appears!", "boss")
            self._emit_log("   " + flavor.boss_tagline(int(time.time())), "boss")
            self._emit_log("Fresh Cursor build found. Engaging --only-upgrade.", "ok")
            self._run_command(
                ["apt-get", "install", "--only-upgrade", "--yes", PACKAGE_NAME],
                "Cursor upgrade", privileged=True)

            version_to = self._installed_version()
            GLib.idle_add(self._set_versions, version_to, candidate)
            self._emit_log("", "info")
            self._emit_log("Boss defeated. Cursor update complete.", "ok")
            self._emit_log(f"Final installed version: {version_to}", "ok")
            outcome = "updated"
            GLib.idle_add(self._spawn_confetti, 220)
            GLib.idle_add(self._finish, False, "Update complete")
        except Exception as exc:
            self._emit_log("", "info")
            self._emit_log(str(exc), "error")
            GLib.idle_add(self._finish, True, "Update stopped")
        finally:
            self._record_progress(outcome, version_from, version_to)

    def _record_progress(self, outcome, version_from, version_to):
        """Persist lifetime stats and surface any freshly unlocked trophies."""
        seconds = time.time() - self.start_time
        try:
            profile = achievements.load()
            unlocked = achievements.record_run(
                profile, result=outcome, seconds=seconds, score=self.score,
                theme=self.theme.key, hour=time.localtime().tm_hour,
                konami=self.konami_used, chaos=self.chaos,
                version_from=version_from, version_to=version_to)
            achievements.save(profile)
        except Exception:
            return  # ponytail: stats are garnish; never let them break the updater
        if self.no_fun:
            return
        total = len(achievements.ACHIEVEMENTS)
        base = len(profile.unlocked) - len(unlocked)  # count before this run's unlocks
        for i, ach in enumerate(unlocked):
            self._emit_log(f"🏆 Achievement unlocked: {ach.name} — {ach.desc}", "ok")
            GLib.idle_add(self._celebrate, ach, base + i + 1, total)


def launch(*, dry_run=False, theme_key=None, difficulty="normal",
           chaos=False, no_fun=False):
    """Open the GUI. Called by entry.py only when a window is actually wanted."""
    theme = themes.get(theme_key)
    app = CursorUpdaterApp(
        theme, dry_run=dry_run, difficulty=difficulty, chaos=chaos, no_fun=no_fun)
    return app.run([])


def main(argv=None):
    # Back-compat shim: `python3 -m cursor_update_arcade.app` still works and
    # routes through the real CLI so all the flags behave identically.
    from .entry import main as cli_main
    return cli_main(argv)


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
