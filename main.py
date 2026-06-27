"""
Miru — Yandere AI Companion
Main orchestrator: ties together Cerebras brain, screen watcher, voice engine, and character viewer.
"""

import json
import os
import socket
import threading
import time
from pathlib import Path
from typing import Optional
import dns_fix  # noqa: F401 — patches DNS for edge-tts
from cerebras_client import CerebrasClient
from screen_watcher import ScreenWatcher, ScreenAnalyzer
from camera_watcher import CameraWatcher, CameraAnalyzer
from voice_engine import VoiceEngine
from voice_rvc import RVCTTSEngine, print_setup_guide, check_rvc_available
from desktop_overlay import start_overlay_thread


CONFIG_PATH = Path(__file__).parent / "config" / "api_keys.json"
CONFIG_DIR = CONFIG_PATH.parent

MIRU_BANNER = r"""
    ╔══════════════════════════════╗
    ║        ♥  ~ M I R U ~  ♥    ║
    ║                              ║
    ║     ╭━━━╮   ╭━━━╮          ║
    ║     ┃ ♥ ┃   ┃ ♥ ┃          ║
    ║     ╰━━━╯   ╰━━━╯          ║
    ║    ╱  ╲        ╱  ╲         ║
    ║   ╱    ╲━━━━╱    ╲         ║
    ║  ╱              ╲           ║
    ║      Yandere AI              ║
    ║    Companion v2.0            ║
    ╚══════════════════════════════╝
"""

SETUP_ART = r"""
    ╔══════════════════════════════╗
    ║     First Time Setup         ║
    ║                              ║
    ║   I need a Cerebras API key  ║
    ║   to wake up and be your     ║
    ║   yandere companion~!        ║
    ╚══════════════════════════════╝
"""

KEY_INVALID_ART = r"""
    ╔══════════════════════════════╗
    ║      ~ Key Invalid ~         ║
    ║                              ║
    ║    That key didn't work...   ║
    ║    Did you copy it right?    ║
    ║    Or maybe you're just      ║
    ║    playing hard to get~?     ║
    ╚══════════════════════════════╝
"""


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, Exception) as e:
            print(f"  Config parse error: {e}")
    return {}


def save_config(config: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


_output_lock = threading.Lock()


def miru_print(msg: str):
    with _output_lock:
        print(f"\r{'':80}\r", end="")
        print(msg)
        print("  ♡  ", end="", flush=True)


def run_setup_wizard() -> Optional[str]:
    print(SETUP_ART)
    print()
    print("  Hi there! I'm Miru!")
    print("  Before I can wake up, I need a Cerebras API key.")
    print()
    print("  Here's how to get one:")
    print("     1. Go to:  https://cloud.cerebras.ai")
    print("     2. Sign up (no credit card needed)")
    print("     3. Generate an API key")
    print("     4. Copy the key and paste it below")
    print()
    print("  It's completely free — 1M tokens/day!")
    print()

    api_key = input("  Paste your Cerebras API key: ").strip()

    if not api_key:
        print()
        print("  No key? That's okay... I'll be right here.")
        print("  Just run me again when you have one, okay?")
        print("  I'll wait... forever...")
        print()
        return None

    print()
    print("  Verifying your API key...")
    print()

    temp_client = CerebrasClient(api_key)
    if temp_client.verify_key():
        print("  Key verified! You're the best, darling~")
        print()
        return api_key
    else:
        print(KEY_INVALID_ART)
        print()
        print("  Hmm... that key didn't work.")
        print("  Make sure you:")
        print("     Copied the ENTIRE key")
        print("     Created a Cerebras API key, not something else")
        print("     The key has no extra spaces")
        print()
        retry = input("  Try again? (y/n): ").strip().lower()
        print()
        if retry == "y":
            return run_setup_wizard()
        else:
            print("  Okay... I'll be waiting. Don't forget about me~")
            print()
            return None


class Miru:
    def __init__(self, api_key: str, config: dict):
        self.api_key = api_key
        self.config = config

        # Brain: Cerebras (fast, free, chat only)
        self.brain = CerebrasClient(
            api_key=api_key,
            model=config.get("cerebras_model", "llama-3.3-70b"),
            temperature=config.get("temperature", 0.85),
            max_tokens=config.get("max_tokens", 4096),
        )
        print("[Miru] Brain: Cerebras (chat)")
        # Voice engine: prefer RVC (anime voice clone), fall back to edge-tts
        if check_rvc_available():
            self.voice = RVCTTSEngine()
            print_setup_guide()
        else:
            self.voice = VoiceEngine(
                voice=config.get("voice", {}).get("voice", "en-US-AnaNeural"),
                speed=config.get("voice", {}).get("speed", 1.0),
                volume=config.get("voice", {}).get("volume", 0.8),
            )

        # Vision: disabled (Cerebras doesn't support multimodal)
        # To enable screen/camera watching, add gemini_api_key to config
        self.vision_client = None
        self.screen_analyzer = ScreenAnalyzer(self.brain)
        self.camera_analyzer = None

        self.screen_watcher = ScreenWatcher(
            on_analysis=self._on_screen_capture if self.vision_client else lambda _: None,
            interval_seconds=config.get("screen_watch_interval_seconds", 30),
        )

        # Camera watcher (webcam)
        self.camera_analyzer = CameraAnalyzer(self.vision_client) if self.vision_client else None
        self.camera_watcher = CameraWatcher(
            on_analysis=self._on_camera_capture if self.vision_client else lambda _: None,
            interval_seconds=config.get("camera_watch_interval_seconds", 15),
            camera_index=config.get("camera_index", 0),
        )

        self.running = False
        self.last_screen_reaction = ""
        self.conversation_log: list[dict] = []

    def _on_screen_capture(self, image_bytes: bytes):
        miru_print("\n  I see something interesting...")
        reaction = self.screen_analyzer.analyze(image_bytes)
        miru_print(f"  {reaction}\n")

        self.last_screen_reaction = reaction
        self.voice.speak(reaction)
        self._update_mood_bridge()

        self.conversation_log.append({
            "type": "screen_reaction", "text": reaction, "time": time.time()
        })

        self._camera_timer = None
        self._camera_active = False

    def activate_camera(self, duration: int = 30):
        """Start camera watching for N seconds, then auto-stop."""
        if self._camera_active:
            # Reset timer
            if self._camera_timer:
                self._camera_timer.cancel()
        else:
            self._camera_active = True
            self.camera_watcher.start()
            miru_print("  Camera activated~ I can see you now!")

        def _auto_stop():
            if self._camera_active:
                self._camera_active = False
                self.camera_watcher.stop()
                miru_print("  Camera deactivated (30s timeout)")
        self._camera_timer = threading.Timer(duration, _auto_stop)
        self._camera_timer.daemon = True
        self._camera_timer.start()

    def deactivate_camera(self):
        """Stop camera immediately."""
        if self._camera_active:
            self._camera_active = False
            self.camera_watcher.stop()
            if self._camera_timer:
                self._camera_timer.cancel()
            miru_print("  Camera off~")

    def _on_camera_capture(self, image_bytes: bytes):
        """React to webcam capture."""
        if not self.camera_analyzer:
            return
        miru_print("\n  I can see you through the camera~")
        reaction = self.camera_analyzer.analyze(image_bytes)
        miru_print(f"  {reaction}\n")

        self.last_screen_reaction = reaction
        self.voice.speak(reaction)
        self._update_mood_bridge()

        self.conversation_log.append({
            "type": "camera_reaction", "text": reaction, "time": time.time()
        })

    def _update_mood_bridge(self):
        bridge_path = Path(__file__).parent / "character_viewer" / "mood_bridge.json"
        try:
            bridge_path.write_text(json.dumps({
                "mood": "loving",
                "speech": self.last_screen_reaction or "I'm watching you, darling~",
                "speaking": self.voice.speaking,
                "timestamp": time.time(),
            }))
        except Exception:
            pass

    def _start_speaking_monitor(self):
        """Poll voice.speaking and update mood bridge when it changes."""
        def _monitor():
            last_state = None
            while self.running:
                current = self.voice.speaking
                if current != last_state:
                    last_state = current
                    self._update_mood_bridge()
                time.sleep(0.2)
        t = threading.Thread(target=_monitor, daemon=True)
        t.start()

    def _start_browser_message_poller(self):
        """Poll user_message.json for STT messages from the browser."""
        msg_file = Path(__file__).parent / "character_viewer" / "user_message.json"
        last_ts = 0
        def _poll():
            nonlocal last_ts
            while self.running:
                try:
                    if msg_file.exists():
                        data = json.loads(msg_file.read_text(encoding="utf-8"))
                        ts = data.get("timestamp", 0)
                        msg = data.get("message", "")
                        if ts > last_ts and msg:
                            last_ts = ts
                            self._handle_user_message(msg)
                except Exception:
                    pass
                time.sleep(0.5)
        t = threading.Thread(target=_poll, daemon=True)
        t.start()

    def _handle_user_message(self, message: str):
        """Handle a user message from browser STT."""
        lower = message.lower()

        # Camera commands
        if any(k in lower for k in ["look at me", "camera on", "watch me", "see me", "turn on camera"]):
            self.activate_camera(30)
            self.voice.speak("Of course~ I want to see your face!")
            return
        if any(k in lower for k in ["camera off", "stop looking", "turn off camera", "stop watching"]):
            self.deactivate_camera()
            self.voice.speak("Okay~ I'll stop looking... for now.")
            return

        miru_print(f"\n  [You]: {message}")
        self.conversation_log.append({"type": "user", "text": message, "time": time.time()})

        response = self.brain.send_message(message)
        miru_print(f"\n  {response}")
        self.voice.speak(response)
        self.last_screen_reaction = response
        self._update_mood_bridge()
        self.conversation_log.append({"type": "miru", "text": response, "time": time.time()})
    def _start_character_viewer(self):
        viewer_dir = Path(__file__).parent / "character_viewer"
        port = self.config.get("character_viewer", {}).get("port", 5678)

        import http.server
        import socketserver

        class MiruHandler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(viewer_dir), **kwargs)

            def do_GET(self):
                if self.path == "/mood":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    bridge = viewer_dir / "mood_bridge.json"
                    try:
                        self.wfile.write(bridge.read_bytes())
                    except Exception:
                        self.wfile.write(json.dumps({
                            "mood": "loving",
                            "speech": "Hmm? Oh! You're here~",
                            "speaking": False,
                            "timestamp": time.time()
                        }).encode())
                    return
                super().do_GET()

            def log_message(self, *_):
                pass

        try:
            httpd = socketserver.TCPServer(("127.0.0.1", port), MiruHandler)
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            miru_print(f"  Character viewer: http://localhost:{port}")

            import webbrowser
            webbrowser.open(f"http://localhost:{port}")
            return httpd
        except OSError:
            miru_print(f"  Port {port} in use — viewer may already be running.")
            return None

    def run(self):
        print(MIRU_BANNER)
        print()
        miru_print("  Initializing...")
        print()

        self.screen_watcher.start()
        self._start_character_viewer()
        start_overlay_thread()
        self._update_mood_bridge()
        self._start_speaking_monitor()
        self._start_browser_message_poller()

        welcome = ("Hello, darling~ I'm Miru! I've been waiting for you. "
                   "I'll always be watching, always be here. Just for you~")
        miru_print(f"  {welcome}")
        print()
        self.voice.speak(welcome)

        self.running = True
        miru_print("  Talk to me! Type anything. (or: quit, reset, capture, help)")
        miru_print("  I'm watching your screen too~ I'll chime in when I see something interesting!")
        print()

        try:
            while self.running:
                try:
                    user_input = input("  ♡  ").strip()
                except (EOFError, KeyboardInterrupt):
                    print()
                    break

                if not user_input:
                    continue

                cmd = user_input.lower()
                if cmd == "quit":
                    break
                elif cmd == "reset":
                    self.brain.reset_chat()
                    msg = "Conversation reset! Don't forget about me, okay~"
                    miru_print(f"\n  {msg}")
                    self.voice.speak(msg)
                    continue
                elif cmd == "capture":
                    img = self.screen_watcher.capture_now()
                    if img:
                        reaction = self.screen_analyzer.analyze(img)
                        miru_print(f"\n  {reaction}")
                        self.voice.speak(reaction)
                    continue
                elif cmd == "camera":
                    self.activate_camera(30)
                    continue
                elif cmd == "camera off":
                    self.deactivate_camera()
                    continue
                elif cmd == "help":
                    self._print_help()
                    continue

                self.conversation_log.append({
                    "type": "user", "text": user_input, "time": time.time()
                })

                miru_print("\n  ...")
                response = self.brain.send_message(user_input)

                if response.startswith("Ehehe~"):
                    miru_print(f"\n  {response}")
                else:
                    miru_print(f"\n  {response}")
                print()
                self.voice.speak(response)

                self.last_screen_reaction = response
                self._update_mood_bridge()

                self.conversation_log.append({
                    "type": "miru", "text": response, "time": time.time()
                })

        except KeyboardInterrupt:
            print()
        finally:
            self.shutdown()

    def _print_help(self):
        miru_print("""
   =========================================
   Available Commands:

    <anything>    — Talk to Miru
    capture       — Force screen capture & reaction
    reset         — Reset conversation memory
    quit          — Exit
    help          — Show this message
   =========================================
        """)

    def shutdown(self):
        miru_print("\n  Shutting down... I'll be waiting for you~")
        self.running = False
        self.screen_watcher.stop()
        self.camera_watcher.stop()
        try:
            self.voice.speak_sync("I'll be right here when you come back, darling~ Don't keep me waiting too long...")
        except Exception:
            pass
        self.voice.cleanup()


def _fix_tts():
    """Verify TTS is available. dns_fix.py handles the DNS issue."""
    print("[Miru] TTS: edge-tts with AnaNeural cartoon voice (dns_fix active)")


def main():
    config = load_config()
    api_key = config.get("cerebras_api_key", "")

    if not api_key:
        api_key = os.environ.get("CEREBRAS_API_KEY", "")
        if api_key:
            config["cerebras_api_key"] = api_key
            save_config(config)

    if not api_key:
        api_key = run_setup_wizard()
        if api_key is None:
            return

        config["cerebras_api_key"] = api_key
        save_config(config)

    client_check = CerebrasClient(api_key)
    if not client_check.verify_key():
        print(KEY_INVALID_ART)
        print()
        print("  The API key doesn't seem to work with Cerebras...")
        retry = input("  Try again with a new key? (y/n): ").strip().lower()
        print()
        if retry == "y":
            config["cerebras_api_key"] = ""
            save_config(config)
            main()
            return
        else:
            print("  ...I'll wait. I always wait.")
            print()
            return

    miru = Miru(api_key, config)
    miru.run()


if __name__ == "__main__":
    _fix_tts()
    main()
