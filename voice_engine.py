"""
Voice Engine — Miru's Voice
Text-to-speech using edge-tts (Microsoft Edge TTS) with SAPI fallback (offline).
Plays via winmm.dll (native Windows MP3 playback) or SAPI direct.
"""

import asyncio
import ctypes
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

import dns_fix  # noqa: F401 — patches DNS for edge-tts behind broken ISP DNS
import edge_tts


class VoiceEngine:
    def __init__(self, voice: str = "en-US-AnaNeural", speed: float = 1.0, volume: float = 0.8):
        self.voice = voice
        self.speed = speed
        self.volume = volume
        self.speaking = False
        self._queue: list[str] = []
        self._queue_lock = threading.Lock()
        self._temp_dir = Path(tempfile.gettempdir()) / "miru_voice"
        self._temp_dir.mkdir(exist_ok=True)
        self._stop_flag = False
        print("[Miru] VoiceEngine v2.0 (pyttsx3 fallback active)")
        self._edge_tts_available = self._test_edge_tts()

    def _test_edge_tts(self) -> bool:
        """Quick check if edge-tts DNS is reachable."""
        import socket
        try:
            socket.setdefaulttimeout(3)
            socket.create_connection(("speech.platform.bing.com", 443), timeout=3)
            return True
        except Exception:
            print("[Miru] edge-tts unreachable (DNS timeout), using offline TTS")
            return False

    async def _generate_audio(self, text: str, output_path: Path) -> bool:
        """Generate MP3 audio from text using edge-tts with SSML expressiveness."""
        try:
            clean_text = text[:500] if len(text) > 500 else text

            rate_pct = int((self.speed - 1.0) * 100)
            rate_str = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"
            vol_pct = int(self.volume * 100)
            vol_str = f"+{vol_pct}%"

            # Add SSML expressiveness: breath marks, emphasis, prosody
            import re
            ssml_text = clean_text
            # Add breath before exclamations and long pauses
            ssml_text = ssml_text.replace('!', '<break time="150ms"/>!')
            ssml_text = ssml_text.replace('...', '<break time="400ms"/>...')
            ssml_text = ssml_text.replace('~', '~<break time="100ms"/>')
            # Wrap in SSML prosody envelope
            ssml_text = (
                '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
                f'<voice name="{self.voice}">'
                f'<prosody rate="{rate_str}" volume="{vol_str}" pitch="+8Hz">'
                f'{ssml_text}'
                '</prosody></voice></speak>'
            )

            communicate = edge_tts.Communicate(
                ssml_text,
                self.voice,
            )
            await communicate.save(str(output_path))
            return output_path.exists() and output_path.stat().st_size > 0
        except Exception as e:
            print(f"[Miru] TTS generation error: {e}")
            return False

    def _play_winmm(self, path: Path) -> bool:
        """Play MP3 using Windows MCI (winmm.dll)."""
        try:
            alias = f"miru_{abs(hash(str(path))) % 100000}"
            path_str = str(path.resolve())
            mci = ctypes.windll.winmm.mciSendStringW

            # Open the file
            result = mci(f'open "{path_str}" type mpegvideo alias {alias}', None, 0, 0)
            if result != 0:
                # Fallback: try without type specifier
                result = mci(f'open "{path_str}" alias {alias}', None, 0, 0)
                if result != 0:
                    return False

            # Play and wait for completion
            mci(f"play {alias} wait", None, 0, 0)
            mci(f"close {alias}", None, 0, 0)
            return True
        except Exception as e:
            print(f"[Miru] winmm playback error: {e}")
            return False

    def _play_wmplayer(self, path: Path) -> bool:
        """Play MP3 using Windows Media Player (fallback)."""
        try:
            subprocess.run(
                ["wmplayer", "/play", "/close", str(path)],
                capture_output=True, timeout=60,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return True
        except Exception:
            return False

    def _play_powershell(self, path: Path) -> bool:
        """Play MP3 using PowerShell MediaPlayer (reliable fallback)."""
        try:
            ps_cmd = (
                f'Add-Type -AssemblyName PresentationCore; '
                f'$p = New-Object System.Windows.Media.MediaPlayer; '
                f'$p.Open([Uri]::new("{path.resolve()}")); '
                f'$p.Play(); '
                f'Start-Sleep -Milliseconds 100; '
                f'while ($p.NaturalDuration.HasTimeSpan -eq $false) {{ Start-Sleep -Milliseconds 50 }}; '
                f'$dur = $p.NaturalDuration.TimeSpan.TotalMilliseconds; '
                f'Start-Sleep -Milliseconds ([Math]::Max($dur - 100, 500)); '
                f'$p.Close()'
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True, timeout=60,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return True
        except Exception:
            return False

    def _play_file(self, path: Path) -> bool:
        """Try multiple playback methods in order."""
        if self._play_winmm(path):
            return True
        if self._play_powershell(path):
            return True
        return self._play_wmplayer(path)

    def _speak_pyttsx3(self, text: str) -> bool:
        """Offline TTS using pyttsx3 (Windows SAPI engine)."""
        try:
            import pyttsx3
            engine = pyttsx3.init()
            # Use female voice (Zira) instead of default male
            for v in engine.getProperty('voices'):
                if 'Zira' in v.name or 'Female' in str(v.gender):
                    engine.setProperty('voice', v.id)
                    break
            engine.setProperty('rate', int(150 * self.speed))
            engine.setProperty('volume', self.volume)
            engine.say(text)
            engine.runAndWait()
            return True
        except Exception as e:
            print(f"[Miru] pyttsx3 error: {e}")
            return False

    def _speak_sapi(self, text: str) -> bool:
        """Fallback: Use Windows SAPI via PowerShell (offline, lower quality)."""
        try:
            escaped = text.replace("'", "''")
            subprocess.run(
                ["powershell", "-NoProfile", "-c",
                 f"(New-Object -ComObject SAPI.SpVoice).Speak('{escaped}')"],
                capture_output=True, timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            return True
        except Exception:
            return False

    def _generate_and_play(self, text: str) -> bool:
        """Generate audio with edge-tts and play it. Falls back to SAPI on failure."""
        if not self._edge_tts_available:
            if self._speak_pyttsx3(text):
                return True
            return self._speak_sapi(text)

        file_id = abs(hash(text + str(time.time()))) % (10 ** 8)
        output_path = self._temp_dir / f"speech_{file_id}.mp3"

        try:
            # Run edge-tts in a new event loop (we're in a background thread)
            loop = asyncio.new_event_loop()
            try:
                success = loop.run_until_complete(self._generate_audio(text, output_path))
            finally:
                loop.close()

            if success and output_path.exists():
                ok = self._play_file(output_path)
                # Cleanup temp file
                try:
                    output_path.unlink(missing_ok=True)
                except Exception:
                    pass
                if ok:
                    return True
                print("[Miru] TTS generated but playback failed, trying SAPI...")
            else:
                print("[Miru] edge-tts generation failed, trying SAPI...")
        except Exception as e:
            print(f"[Miru] edge-tts error: {e}, trying SAPI...")
            try:
                output_path.unlink(missing_ok=True)
            except Exception:
                pass

        # Mark edge-tts as unavailable if it keeps failing
        self._edge_tts_available = False
        if self._speak_pyttsx3(text):
            return True
        return self._speak_sapi(text)

    def _play_async(self, text: str):
        """Queue text for async speaking."""
        if self.speaking:
            with self._queue_lock:
                self._queue.append(text)
            return

        self.speaking = True
        self._stop_flag = False

        def _run():
            texts_to_speak = [text]
            try:
                while texts_to_speak and not self._stop_flag:
                    t = texts_to_speak.pop(0)
                    if self._stop_flag:
                        break
                    self._generate_and_play(t)

                    with self._queue_lock:
                        if self._queue and not self._stop_flag:
                            texts_to_speak.extend(self._queue)
                            self._queue.clear()
            except Exception as e:
                print(f"[Miru] Voice thread error: {e}")
            finally:
                self.speaking = False

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()

    def speak(self, text: str):
        """Speak text asynchronously (non-blocking)."""
        if not text or not text.strip():
            return
        self._play_async(text.strip())

    def speak_sync(self, text: str) -> bool:
        """Speak text synchronously (blocking)."""
        if not text or not text.strip():
            return False
        return self._generate_and_play(text.strip())

    def stop_speaking(self):
        """Stop all current and queued speech."""
        self._stop_flag = True
        with self._queue_lock:
            self._queue.clear()
        try:
            ctypes.windll.winmm.mciSendStringW("stop all", None, 0, 0)
        except Exception:
            pass
        self.speaking = False

    def set_voice(self, voice_name: str):
        """Change the TTS voice."""
        self.voice = voice_name
        print(f"[Miru] Voice changed to {voice_name}")

    def list_available_voices(self) -> list:
        """List all available edge-tts voices."""
        try:
            voices = asyncio.run(edge_tts.list_voices())
            return [(v["ShortName"], v["Locale"], v["Gender"]) for v in voices]
        except Exception:
            return []

    def cleanup(self):
        """Clean up temp files and stop speech."""
        self.stop_speaking()
        try:
            for f in self._temp_dir.glob("speech_*.mp3"):
                f.unlink(missing_ok=True)
        except Exception:
            pass
