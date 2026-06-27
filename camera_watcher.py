"""
Camera Watcher — Miru's Eyes (Webcam)
Captures webcam frames periodically and analyzes them with AI Vision.
Works alongside screen_watcher for dual-vision mode.
"""

import cv2
import io
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
from PIL import Image


class CameraWatcher:
    def __init__(self, on_analysis: Callable[[bytes], None], interval_seconds: int = 15, camera_index: int = 0):
        """
        Initialize the camera watcher.

        Args:
            on_analysis: Callback to handle vision analysis results (receives PNG bytes)
            interval_seconds: How often to capture and analyze (default 15s)
            camera_index: Webcam index (0 = default camera)
        """
        self.interval = interval_seconds
        self.on_analysis = on_analysis
        self.camera_index = camera_index
        self.running = False
        self._thread: Optional[threading.Thread] = None
        self._cap = None
        self._last_hash = None
        self._last_analysis_time = 0
        self._min_analysis_interval = 10  # Don't analyze more than once per 10s

    def start(self):
        """Start the camera watcher in a background thread."""
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._watch_loop, daemon=True)
        self._thread.start()
        print("[Miru]  Camera watcher started")

    def stop(self):
        """Stop the camera watcher."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=5)
        if self._cap:
            self._cap.release()
            self._cap = None
        print("[Miru]  Camera watcher stopped")

    def _open_camera(self) -> bool:
        """Open the webcam. Returns True if successful."""
        try:
            if self._cap is None or not self._cap.isOpened():
                self._cap = cv2.VideoCapture(self.camera_index)
                if not self._cap.isOpened():
                    print(f"[Miru]  Cannot open camera {self.camera_index}")
                    return False
                # Set resolution
                self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            return True
        except Exception as e:
            print(f"[Miru]  Camera error: {e}")
            return False

    def _capture_frame(self) -> Optional[bytes]:
        """Capture a webcam frame and return PNG bytes."""
        if not self._open_camera():
            return None
        try:
            ret, frame = self._cap.read()
            if not ret or frame is None:
                return None

            # Convert BGR (OpenCV) to RGB (PIL)
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame_rgb)

            # Resize for API efficiency
            if img.width > 640:
                ratio = 640 / img.width
                new_size = (640, int(img.height * ratio))
                img = img.resize(new_size, Image.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            return buf.getvalue()
        except Exception as e:
            print(f"[Miru]  Camera capture error: {e}")
            return None

    def _compute_hash(self, image_bytes: bytes) -> str:
        """Quick hash to detect significant changes."""
        import hashlib
        sample = image_bytes[:5120] + image_bytes[-5120:]
        return hashlib.md5(sample).hexdigest()

    def _should_analyze(self, image_bytes: bytes) -> bool:
        """Check if frame changed enough to warrant analysis."""
        current_hash = self._compute_hash(image_bytes)
        if current_hash == self._last_hash:
            return False
        now = time.time()
        if now - self._last_analysis_time < self._min_analysis_interval:
            return False
        self._last_hash = current_hash
        return True

    def _watch_loop(self):
        """Main watcher loop — runs in background thread."""
        time.sleep(3)  # Initial delay

        while self.running:
            try:
                frame_bytes = self._capture_frame()
                if frame_bytes and self._should_analyze(frame_bytes):
                    self._last_analysis_time = time.time()
                    if self.on_analysis:
                        self.on_analysis(frame_bytes)
                elif frame_bytes is None:
                    time.sleep(3)
                    continue
            except Exception as e:
                print(f"[Miru]  Camera loop error: {e}")

            for _ in range(self.interval):
                if not self.running:
                    break
                time.sleep(1)

    def capture_now(self) -> Optional[bytes]:
        """Immediately capture a webcam frame."""
        return self._capture_frame()


class CameraAnalyzer:
    """Analyzes webcam captures using AI Vision."""

    def __init__(self, ai_client):
        self.ai = ai_client
        self.last_reaction = ""
        self.reaction_count = 0

    def analyze(self, image_bytes: bytes) -> str:
        """Analyze a webcam capture and return a yandere reaction."""
        self.reaction_count += 1
        analysis = self.ai.analyze_screenshot(image_bytes)
        self.last_reaction = analysis
        return analysis

    def get_last_reaction(self) -> str:
        return self.last_reaction
