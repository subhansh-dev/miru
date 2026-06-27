# Voice Samples for Miru RVC

Drop an anime voice sample here (WAV or MP3, 10-60 seconds).

## Requirements:
- Clean audio, no background music/noise
- Single speaker only
- 10-60 seconds is ideal
- WAV format preferred (MP3 works too)

## Where to get samples:
- Anime character voice clips
- Vocaloid voice banks
- VTuber voice samples
- Any anime-style female voice you like

## How it works:
1. edge-tts generates base speech
2. RVC converts it to sound like the voice sample
3. Result: anime-style voice that matches your chosen character

## Setup on GPU machine:
```
pip install rvc-python
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

Then run `python -B main.py` — RVC auto-activates!
