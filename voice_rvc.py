"""
RVC Voice Engine — Miru's Anime Voice Clone
============================================
Uses RVC (Retrieval-based Voice Conversion) to convert edge-tts audio
into an anime character voice. Falls back to edge-tts if RVC unavailable.

Setup:
  1. Drop an anime voice sample (10-60 seconds, WAV/MP3) in voice_samples/
  2. Install RVC: pip install rvc-python
  3. Run miru — it auto-detects the sample and uses RVC

Requires: NVIDIA GPU with 4GB+ VRAM, 8GB+ RAM
"""

import os
import io
import tempfile
import hashlib
import time
from pathlib import Path
from typing import Optional

VOICE_SAMPLES_DIR = Path(__file__).parent / "voice_samples"
RVC_CACHE_DIR = Path(tempfile.gettempdir()) / "miru_rvc_cache"

# ─── RVC Availability Check ─────────────────────────────────────

_rvc_available = False
_rvc_model = None
_rvc_model_path = None

def check_rvc_available() -> bool:
    """Check if RVC can be imported and a voice sample exists."""
    global _rvc_available
    try:
        from rvc_python import RVCInference
        samples = list(VOICE_SAMPLES_DIR.glob("*.wav")) + list(VOICE_SAMPLES_DIR.glob("*.mp3"))
        _rvc_available = len(samples) > 0
        return _rvc_available
    except ImportError:
        return False

def get_voice_sample() -> Optional[Path]:
    """Get the first voice sample from voice_samples/."""
    for ext in ["*.wav", "*.mp3", "*.flac", "*.ogg"]:
        samples = list(VOICE_SAMPLES_DIR.glob(ext))
        if samples:
            return samples[0]
    return None

# ─── RVC Inference ──────────────────────────────────────────────

def init_rvc():
    """Initialize RVC model from voice sample."""
    global _rvc_model, _rvc_model_path
    
    if not check_rvc_available():
        return False
    
    sample = get_voice_sample()
    if not sample:
        print("[Miru] No voice sample in voice_samples/")
        return False
    
    try:
        from rvc_python import RVCInference
        
        # Check if we have a pre-trained model or need to train
        model_dir = Path(__file__).parent / "rvc_models"
        model_dir.mkdir(exist_ok=True)
        
        # Look for existing model
        model_files = list(model_dir.glob("*.pth"))
        if model_files:
            _rvc_model_path = model_files[0]
        else:
            # Use the voice sample directly (RVC can do zero-shot conversion)
            _rvc_model_path = sample
        
        _rvc_model = RVCInference(
            model_path=str(_rvc_model_path),
            device="cuda:0" if _check_cuda() else "cpu",
        )
        print(f"[Miru] RVC initialized with: {sample.name}")
        return True
        
    except Exception as e:
        print(f"[Miru] RVC init failed: {e}")
        return False

def _check_cuda() -> bool:
    """Check if CUDA (NVIDIA GPU) is available."""
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False

def convert_voice(input_audio_path: str, output_audio_path: str) -> bool:
    """Convert TTS audio to anime voice using RVC."""
    global _rvc_model
    
    if _rvc_model is None:
        if not init_rvc():
            return False
    
    try:
        _rvc_model.infer(
            input_path=input_audio_path,
            output_path=output_audio_path,
            f0_up_key=0,        # Pitch shift (0 = no change, +12 = one octave up)
            f0_method="rmvpe",  # Pitch extraction method
            filter_radius=3,    # Median filter radius for pitch
            rms_mix_rate=0.25,  # Volume envelope mixing
            protect=0.33,       # Protect consonants (0=off, 0.5=full)
        )
        return os.path.exists(output_audio_path) and os.path.getsize(output_audio_path) > 0
    except Exception as e:
        print(f"[Miru] RVC conversion failed: {e}")
        return False

# ─── Voice Pipeline ─────────────────────────────────────────────

class RVCTTSEngine:
    """
    Full TTS pipeline: edge-tts -> RVC voice conversion -> play
    
    Fallback chain:
    1. edge-tts + RVC conversion (anime voice clone)
    2. edge-tts only (default AnaNeural voice)
    3. pyttsx3 (offline Windows voice)
    """
    
    def __init__(self):
        self.base_engine = None  # edge-tts or pyttsx3
        self.rvc_enabled = False
        self._cache = {}
        self.speaking = False
        self._queue = []
        self._queue_lock = __import__('threading').Lock()
        self._stop_flag = False
        
        # Initialize
        self._setup_base_engine()
        self._setup_rvc()
    
    def _setup_base_engine(self):
        """Set up base TTS engine (edge-tts with DNS fix)."""
        try:
            import dns_fix  # noqa: F401
            import edge_tts
            self.base_engine = "edge-tts"
            print("[Miru] Base TTS: edge-tts (AnaNeural)")
        except Exception:
            self.base_engine = "pyttsx3"
            print("[Miru] Base TTS: pyttsx3 (offline)")
    
    def _setup_rvc(self):
        """Set up RVC voice conversion if available."""
        if check_rvc_available():
            sample = get_voice_sample()
            if sample:
                self.rvc_enabled = True
                print(f"[Miru] RVC: enabled (sample: {sample.name})")
                # Pre-initialize
                init_rvc()
            else:
                print("[Miru] RVC: disabled (no voice sample in voice_samples/)")
        else:
            print("[Miru] RVC: disabled (pip install rvc-python on a GPU machine)")
    
    def _speak_sync(self, text: str) -> bool:
        """Speak text synchronously with RVC voice conversion."""
        if not text or not text.strip():
            return False
        
        # Cache check
        cache_key = hashlib.md5(text.encode()).hexdigest()
        cached = self._cache.get(cache_key)
        if cached and os.path.exists(cached):
            return self._play_audio(cached)
        
        # Generate base TTS
        base_path = self._generate_base_tts(text)
        if not base_path:
            return False
        
        # Convert with RVC if available
        if self.rvc_enabled and _rvc_model is not None:
            rvc_path = str(RVC_CACHE_DIR / f"{cache_key}_rvc.wav")
            if convert_voice(base_path, rvc_path):
                self._cache[cache_key] = rvc_path
                # Cleanup base
                try: os.remove(base_path)
                except: pass
                return self._play_audio(rvc_path)
        
        # Fallback: play base TTS directly
        self._cache[cache_key] = base_path
        return self._play_audio(base_path)
    
    def _generate_base_tts(self, text: str) -> Optional[str]:
        """Generate base TTS audio file."""
        RVC_CACHE_DIR.mkdir(exist_ok=True)
        file_id = abs(hash(text + str(time.time()))) % (10 ** 8)
        output_path = str(RVC_CACHE_DIR / f"{file_id}_base.mp3")
        
        if self.base_engine == "edge-tts":
            try:
                import asyncio
                import edge_tts
                
                # SSML with expressiveness
                rate_str = "+10%"
                vol_str = "+20%"
                ssml_text = text
                ssml_text = ssml_text.replace('!', '<break time="150ms"/>!')
                ssml_text = ssml_text.replace('...', '<break time="400ms"/>...')
                ssml_text = ssml_text.replace('~', '~<break time="100ms"/>')
                ssml_text = (
                    '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
                    f'<voice name="en-US-AnaNeural">'
                    f'<prosody rate="{rate_str}" volume="{vol_str}" pitch="+8Hz">'
                    f'{ssml_text}'
                    '</prosody></voice></speak>'
                )
                
                async def _gen():
                    c = edge_tts.Communicate(ssml_text, "en-US-AnaNeural")
                    await c.save(output_path)
                
                asyncio.run(_gen())
                return output_path if os.path.exists(output_path) else None
            except Exception as e:
                print(f"[Miru] edge-tts error: {e}")
                return self._generate_pyttsx3(text, output_path)
        else:
            return self._generate_pyttsx3(text, output_path)
    
    def _generate_pyttsx3(self, text: str, output_path: str) -> Optional[str]:
        """Generate TTS with pyttsx3 as fallback."""
        try:
            import pyttsx3
            engine = pyttsx3.init()
            for v in engine.getProperty('voices'):
                if 'Zira' in v.name:
                    engine.setProperty('voice', v.id)
                    break
            engine.setProperty('rate', 160)
            engine.save_to_file(text, output_path)
            engine.runAndWait()
            return output_path if os.path.exists(output_path) else None
        except Exception as e:
            print(f"[Miru] pyttsx3 error: {e}")
            return None
    
    def _play_audio(self, path: str) -> bool:
        """Play audio file using system player."""
        import ctypes
        try:
            alias = f"miru_{abs(hash(path)) % 100000}"
            mci = ctypes.windll.winmm.mciSendStringW
            result = mci(f'open "{path}" type mpegvideo alias {alias}', None, 0, 0)
            if result != 0:
                result = mci(f'open "{path}" alias {alias}', None, 0, 0)
                if result != 0:
                    return False
            mci(f"play {alias} wait", None, 0, 0)
            mci(f"close {alias}", None, 0, 0)
            return True
        except Exception as e:
            print(f"[Miru] Playback error: {e}")
            return False
    
    def speak(self, text: str):
        """Speak text asynchronously (non-blocking)."""
        if not text or not text.strip():
            return
        import threading
        def _run():
            self.speaking = True
            try:
                self._speak_sync(text.strip())
            finally:
                self.speaking = False
        t = threading.Thread(target=_run, daemon=True)
        t.start()
    
    def speak_sync(self, text: str) -> bool:
        """Speak text synchronously (blocking)."""
        if not text or not text.strip():
            return False
        self.speaking = True
        try:
            return self._speak_sync(text.strip())
        finally:
            self.speaking = False
    
    def stop_speaking(self):
        """Stop all current and queued speech."""
        self._stop_flag = True
        self.speaking = False
    
    def cleanup(self):
        """Clean up temp files."""
        self.stop_speaking()
        try:
            for f in RVC_CACHE_DIR.glob("*"):
                f.unlink(missing_ok=True)
        except Exception:
            pass

# ─── Setup Instructions ─────────────────────────────────────────

def print_setup_guide():
    """Print RVC setup instructions."""
    print("""
╔══════════════════════════════════════════════╗
║     RVC Voice Cloning Setup for Miru         ║
╠══════════════════════════════════════════════╣
║                                              ║
║  1. Get a voice sample (10-60 seconds):      ║
║     - Anime character clip (WAV/MP3)         ║
║     - Clean audio, no background noise       ║
║     - Put it in: voice_samples/              ║
║                                              ║
║  2. Install RVC (needs GPU laptop):          ║
║     pip install rvc-python                   ║
║     pip install torch torchvision            ║
║                                              ║
║  3. Run miru — RVC auto-activates!           ║
║                                              ║
║  Requirements:                               ║
║    - NVIDIA GPU with 4GB+ VRAM              ║
║    - 8GB+ RAM                                ║
║    - Python 3.10+                            ║
║                                              ║
║  Without GPU: Uses edge-tts AnaNeural voice  ║
╚══════════════════════════════════════════════╝
""")
