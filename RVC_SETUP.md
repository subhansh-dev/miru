# Miru — RVC Voice Cloning Setup Guide

## What is RVC?

RVC (Retrieval-based Voice Conversion) converts any voice into a target voice. You give it a 10-60 second anime voice sample, and it makes Miru sound like that character. It runs locally on your machine — no API keys, no cloud, no cost.

## Requirements

| Spec | Minimum | Recommended |
|------|---------|-------------|
| GPU  | NVIDIA 4GB VRAM | NVIDIA 8GB+ VRAM |
| RAM  | 8GB | 16GB |
| CPU  | Any (GPU does the work) | — |
| Disk | 2GB free | 5GB free |
| OS   | Windows 10/11 | — |

> **No GPU?** Miru falls back to edge-tts (AnaNeural cartoon voice) automatically. Still works, just not a cloned voice.

## Quick Setup (5 minutes)

### Step 1: Install PyTorch with CUDA

```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

For CUDA 11.8 instead:
```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

Verify it works:
```bash
python -c "import torch; print(torch.cuda.is_available())"
# Should print: True
```

### Step 2: Install RVC

```bash
pip install rvc-python
```

### Step 3: Get a Voice Sample

Drop an audio file in `voice_samples/` folder. Requirements:

- **Format:** WAV (preferred) or MP3
- **Duration:** 10-60 seconds (20-30s is ideal)
- **Quality:** Clean audio, no background music or noise
- **Content:** Single speaker, clear speech, some emotion
- **Style:** Anime character voice, VTuber clip, vocaloid sample

Where to find samples:
- YouTube anime clips → download with `yt-dlp`
- VTuber highlight clips
- Anime soundboards
- Vocaloid voice demos

### Step 4: Run Miru

```bash
python -B main.py
```

You should see:
```
[Miru] RVC: enabled (sample: your_voice_sample.wav)
╔══════════════════════════════════════════════╗
║     RVC Voice Cloning Setup for Miru         ║
╚══════════════════════════════════════════════╝
```

If you see `RVC: disabled`, check that:
1. `rvc-python` is installed (`pip show rvc-python`)
2. A voice sample exists in `voice_samples/`
3. PyTorch CUDA works (`python -c "import torch; print(torch.cuda.is_available())"`)

## How It Works

```
User types message
       ↓
Cerebras/Gemini generates response text
       ↓
edge-tts generates base speech (AnaNeural voice)
       ↓
RVC converts speech → anime voice clone
       ↓
Audio plays + waveform animates in browser
```

## Tuning the Voice

Edit `voice_rvc.py` → `convert_voice()` to adjust:

| Parameter | Default | Effect |
|-----------|---------|--------|
| `f0_up_key` | 0 | Pitch shift (±12 = one octave) |
| `filter_radius` | 3 | Pitch smoothing (higher = smoother) |
| `rms_mix_rate` | 0.25 | Volume envelope mixing |
| `protect` | 0.33 | Protect consonants (0=off, 0.5=full) |

For a more anime/cute voice, try:
```python
f0_up_key=3,    # Slightly higher pitch
protect=0.5,    # Keep consonants clear
```

For a deeper/mature voice:
```python
f0_up_key=-3,   # Lower pitch
protect=0.2,    # Less consonant protection
```

## Fallback Chain

Miru always works, even without RVC:

```
1. RVC + edge-tts  →  Anime voice clone (best quality)
2. edge-tts only   →  AnaNeural cartoon voice (good quality)
3. pyttsx3         →  Windows Zira voice (basic, offline)
```

## Troubleshooting

### "CUDA out of memory"
- Close other GPU-heavy apps (games, Stable Diffusion, etc.)
- Reduce `f0_up_key` to 0
- Try a shorter voice sample (10-15 seconds)

### "No module named rvc_python"
```bash
pip install rvc-python
# If that fails:
pip install git+https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI.git
```

### Voice sounds robotic/noisy
- Use a cleaner voice sample (no background noise)
- Increase `filter_radius` to 5
- Make sure the sample is a single speaker

### RVC is too slow
- Make sure you have a GPU (not CPU mode)
- First run is slow (model loading); subsequent runs are fast
- Close other GPU apps

### edge-tts DNS error
Already fixed — `dns_fix.py` patches the DNS automatically. If it still fails:
```bash
# Add to Windows hosts file (run as admin):
echo 150.171.28.10 speech.platform.bing.com >> C:\Windows\System32\drivers\etc\hosts
```

## Without GPU (Edge-tts Only)

If you don't have a GPU, Miru still works great:

1. AnaNeural is Microsoft's cartoon/character voice — already sounds anime-ish
2. SSML adds breath marks (`!`, `...`, `~`) for naturalness
3. Pitch is raised +8Hz for cuteness
4. Falls back to pyttsx3 if edge-tts DNS is broken

No setup needed — works out of the box.

## File Reference

| File | Purpose |
|------|---------|
| `voice_engine.py` | Base TTS (edge-tts + SSML + pyttsx3 fallback) |
| `voice_rvc.py` | RVC voice cloning wrapper |
| `dns_fix.py` | DNS fix for edge-tts behind broken ISP DNS |
| `voice_samples/` | Drop your anime voice clip here |
| `rvc_models/` | Auto-created RVC model cache |
| `character_viewer/models/` | VRM 3D character model |
| `character_viewer/backgrounds/` | Background images |
