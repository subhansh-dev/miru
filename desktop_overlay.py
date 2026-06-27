"""
Desktop Overlay — Miru's Always-On-Top Window
A transparent tkinter overlay that stays above all windows.
Shows Miru's face, mood, and latest speech.
Communicates with main.py via mood_bridge.json.
"""

import json
import math
import os
import threading
import time
import tkinter as tk
from pathlib import Path
from typing import Optional

MOOD_BRIDGE = Path(__file__).parent / "character_viewer" / "mood_bridge.json"

# ── Colors ───────────────────────────────────────────────────────

BG = "#0a0a12"
PINK = "#ff3388"
PINK_DIM = "#aa2255"
CYAN = "#00e5ff"
TEXT = "#e0c8d8"
TEXT_DIM = "#806070"
GLASS = "#12101a"


class MiruOverlay:
    """Always-on-top transparent overlay showing Miru's state."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Miru")
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.92)
        self.root.overrideredirect(True)  # No title bar
        self.root.configure(bg=BG)

        # Position: bottom-right corner
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        w, h = 320, 180
        x = screen_w - w - 20
        y = screen_h - h - 60
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        # Make draggable
        self._drag_data = {"x": 0, "y": 0}
        self.root.bind("<Button-1>", self._start_drag)
        self.root.bind("<B1-Motion>", self._do_drag)

        # ── UI Elements ──

        # Name tag
        self.name_label = tk.Label(
            self.root, text="♡ MIRU", font=("Segoe UI", 11, "bold"),
            fg=PINK, bg=BG, anchor="w"
        )
        self.name_label.pack(fill="x", padx=12, pady=(8, 0))

        # Mood indicator
        self.mood_label = tk.Label(
            self.root, text="● loving", font=("Segoe UI", 9),
            fg="#44cc88", bg=BG, anchor="w"
        )
        self.mood_label.pack(fill="x", padx=12)

        # Speech text
        self.speech_label = tk.Label(
            self.root, text="Booting up...", font=("Segoe UI", 10),
            fg=TEXT, bg=GLASS, anchor="w", wraplength=290, justify="left",
            padx=10, pady=8
        )
        self.speech_label.pack(fill="both", expand=True, padx=10, pady=(6, 6))

        # Speaking indicator
        self.speaking_label = tk.Label(
            self.root, text="", font=("Segoe UI", 8),
            fg=PINK, bg=BG, anchor="e"
        )
        self.speaking_label.pack(fill="x", padx=12, pady=(0, 6))

        # Close button (tiny, top-right)
        self.close_btn = tk.Label(
            self.root, text="×", font=("Segoe UI", 10),
            fg=TEXT_DIM, bg=BG, cursor="hand2"
        )
        self.close_btn.place(relx=1.0, x=-12, y=4, anchor="ne")
        self.close_btn.bind("<Button-1>", lambda e: self.close())

        # State
        self._running = True
        self._waveform_frames = ["▁", "▂", "▃", "▄", "▅", "▆", "▅", "▄", "▃", "▂"]
        self._waveform_idx = 0
        self._is_speaking = False

        # Start polling
        self._poll_mood()
        self._animate_speaking()

    def _start_drag(self, event):
        self._drag_data["x"] = event.x
        self._drag_data["y"] = event.y

    def _do_drag(self, event):
        x = self.root.winfo_x() + event.x - self._drag_data["x"]
        y = self.root.winfo_y() + event.y - self._drag_data["y"]
        self.root.geometry(f"+{x}+{y}")

    def _poll_mood(self):
        """Poll mood_bridge.json for updates."""
        if not self._running:
            return
        try:
            if MOOD_BRIDGE.exists():
                data = json.loads(MOOD_BRIDGE.read_text(encoding="utf-8"))
                mood = data.get("mood", "loving")
                speech = data.get("speech", "")
                speaking = data.get("speaking", False)

                # Update mood
                mood_colors = {
                    "loving": "#44cc88", "playful": "#ffaa55", "jealous": "#ff3344",
                    "protective": "#cc2255", "sad": "#6688cc", "yandere": "#cc0055",
                }
                color = mood_colors.get(mood, "#44cc88")
                self.mood_label.config(text=f"● {mood}", fg=color)

                # Update speech
                if speech:
                    display = speech[:120] + ("..." if len(speech) > 120 else "")
                    self.speech_label.config(text=display)

                # Update speaking state
                self._is_speaking = speaking
        except Exception:
            pass

        self.root.after(2000, self._poll_mood)

    def _animate_speaking(self):
        """Animate the speaking waveform indicator."""
        if not self._running:
            return
        if self._is_speaking:
            frame = self._waveform_frames[self._waveform_idx % len(self._waveform_frames)]
            bars = f"{frame} {frame} {frame} {frame} {frame}"
            self.speaking_label.config(text=bars, fg=PINK)
            self._waveform_idx += 1
        else:
            self.speaking_label.config(text="")
        self.root.after(100, self._animate_speaking)

    def close(self):
        """Close the overlay."""
        self._running = False
        self.root.destroy()

    def run(self):
        """Start the overlay main loop."""
        self.root.mainloop()


def start_overlay_thread():
    """Start the overlay in a background thread."""
    def _run():
        overlay = MiruOverlay()
        overlay.run()
    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return t


if __name__ == "__main__":
    overlay = MiruOverlay()
    overlay.run()
