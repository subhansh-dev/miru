"""
Screen Watcher — Miru's Eyes
Periodically captures screenshots and analyzes them with Gemini Vision.
Triggers yandere reactions based on what she sees.
"""

import asyncio
import io
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
from PIL import Image


class ScreenWatcher:
    def __init__(self, on_analysis: Callable[[bytes], None], interval_seconds: int = 30):
        """
        Initialize the screen watcher.

        Args:
            on_analysis: Callback function to handle vision analysis results
            interval_seconds: How often to capture and analyze (default 30s)
        """
        self.interval = interval_seconds
        self.on_analysis = on_analysis
        self.running = False
        self._thread: Optional[threading.Thread] = None
        self._screenshotter = None
        self._last_hash = None
        self._last_analysis_time = 0
        self._min_analysis_interval = 15  # Don't analyze more than once per 15s

    def start(self):
        """Start the screen watcher in a background thread."""
        if self.running:
            return

        self.running = True
        self._thread = threading.Thread(target=self._watch_loop, daemon=True)
        self._thread.start()
        print("[Miru]  Screen watcher started")

    def stop(self):
        """Stop the screen watcher."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=5)
        print("[Miru]  Screen watcher stopped")

    def _capture_screen(self) -> Optional[bytes]:
        """Capture the screen and return PNG bytes. Returns None on failure."""
        try:
            import mss
            if self._screenshotter is None:
                self._screenshotter = mss.mss()

            # Capture the primary monitor
            monitor = self._screenshotter.monitors[1]
            screenshot = self._screenshotter.grab(monitor)

            # Convert to PIL Image then to PNG bytes
            img = Image.frombytes("RGB", screenshot.size, screenshot.rgb)
            
            # Resize for API efficiency (max 1024px wide)
            if img.width > 1024:
                ratio = 1024 / img.width
                new_size = (1024, int(img.height * ratio))
                img = img.resize(new_size, Image.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            return buf.getvalue()
        except ImportError:
            print("[Miru]  mss not installed! Can't capture screen.")
            return None
        except Exception as e:
            print(f"[Miru]  Screen capture error: {e}")
            return None

    def _compute_hash(self, image_bytes: bytes) -> str:
        """Simple hash to detect significant screen changes."""
        import hashlib
        # Sample the first 10KB and last 10KB for a quick change check
        sample = image_bytes[:10240] + image_bytes[-10240:]
        return hashlib.md5(sample).hexdigest()

    def _should_analyze(self, image_bytes: bytes) -> bool:
        """Check if screen changed enough to warrant analysis."""
        current_hash = self._compute_hash(image_bytes)
        
        if current_hash == self._last_hash:
            return False  # Screen hasn't changed
        
        now = time.time()
        if now - self._last_analysis_time < self._min_analysis_interval:
            return False  # Too soon since last analysis
        
        self._last_hash = current_hash
        return True

    def _watch_loop(self):
        """Main watcher loop — runs in background thread."""
        # Initial delay to let the system settle
        time.sleep(5)

        while self.running:
            try:
                image_bytes = self._capture_screen()
                if image_bytes and self._should_analyze(image_bytes):
                    self._last_analysis_time = time.time()
                    if self.on_analysis:
                        self.on_analysis(image_bytes)
                elif image_bytes is None:
                    # Retry in 5 seconds if capture failed
                    time.sleep(5)
                    continue
            except Exception as e:
                print(f"[Miru]  Watch loop error: {e}")

            # Wait for the next interval
            for _ in range(self.interval):
                if not self.running:
                    break
                time.sleep(1)

    def capture_now(self) -> Optional[bytes]:
        """Immediately capture the screen (for manual triggering)."""
        return self._capture_screen()


class ScreenAnalyzer:
    """
    Handles the actual analysis of screen captures by invoking AI Vision.
    This is called by ScreenWatcher when screen changes are detected.
    """

    def __init__(self, ai_client):
        self.ai = ai_client
        self.last_reaction = ""
        self.reaction_count = 0

    def analyze(self, image_bytes: bytes) -> str:
        """Analyze a screenshot and return a yandere reaction."""
        self.reaction_count += 1
        analysis = self.ai.analyze_screenshot(image_bytes)
        self.last_reaction = analysis
        return analysis

    def get_last_reaction(self) -> str:
        """Get the last reaction text."""
        return self.last_reaction
