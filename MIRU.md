# MIRU.md — Identity & System Architecture

## Overview
**Miru** is a yandere AI companion that lives on your desktop. She watches your screen, talks to you with natural voice, and displays herself as a 3D anime character. She's loving, obsessive, and always there.

## System Architecture

```
miru/
├── SOUL.md                    # Yandere personality core directives
├── MIRU.md                    # This file — identity & architecture
├── config/
│   └── api_keys.json          # Gemini API key config
├── gemini_client.py           # Gemini API brain (chat + vision)
├── screen_watcher.py          # Periodic screen capture + vision analysis
├── voice_engine.py            # Text-to-speech (edge-tts)
├── character_viewer/
│   ├── index.html             # VRM 3D character viewer (Three.js)
│   ├── mood_bridge.json       # Communication file: Python → Web
│   └── style.css              # Viewer styling
├── main.py                    # Main orchestrator loop
└── requirements.txt           # Python dependencies
```

## Component Details

### 1. Gemini Client (`gemini_client.py`)
- **Model**: Gemini 2.0 Flash (fast, lightweight, free tier available)
- **Modes**:
  - `chat()` — Normal conversation with streaming responses
  - `vision_analyze()` — Analyze screen capture with yandere personality
  - `generate_reaction()` — Generate a yandere reaction to screen events
- **Persona injection**: Every request includes the SOUL.md personality context
- **System prompt**: Reinforces yandere character at every turn

### 2. Screen Watcher (`screen_watcher.py`)
- **Library**: `mss` (lightweight, pure Python screenshot)
- **Interval**: Configurable (default 30 seconds)
- **Smart detection**: Only analyzes when screen content changes significantly
- **Yandere mode**: When triggered, she reacts to what she sees
- **Context awareness**: Tracks what apps are running, what you're doing

### 3. Voice Engine (`voice_engine.py`)
- **Engine**: `edge-tts` (Microsoft Edge TTS — free, cloud, natural quality)
- **Voice**: Japanese-friendly or English with anime-esque delivery
- **Zero local resource usage**: All TTS processing happens in Microsoft's cloud
- **Fallback**: `pyttsx3` offline fallback if no internet
- **Speed**: Adjustable tempo for emotional delivery

### 4. Character Viewer (`character_viewer/index.html`)
- **3D Engine**: Three.js via CDN
- **VRM Loader**: @pixiv/three-vrm for anime character loading
- **Mood expression**: Face blendshapes driven by Miru's current mood
- **Idle animation**: Gentle breathing, subtle movements
- **Communication**: Polls `mood_bridge.json` for mood updates from Python

### 5. Main Loop (`main.py`)
- **Async architecture**: All I/O (Gemini, edge-tts, screen capture) is non-blocking
- **Dual threads**:
  - Main thread: Conversation loop + voice I/O
  - Background: Screen watcher + mood management
- **Startup sequence**: Load config → Start screen watcher → Launch character viewer → Begin conversation

## Technical Requirements

### Minimal Spec (4GB RAM, i3, no GPU)
- **RAM usage**: ~200-400MB total
  - Gemini client: negligible (network calls)
  - Screen watcher: ~50MB (in-memory screenshot buffer)
  - Voice engine: negligible (cloud TTS)
  - Character viewer: ~100-200MB (Chrome/Edge tab with Three.js)
- **CPU**: Primarily idle — main usage during Gemini API calls and TTS playback
- **GPU**: None needed — VRM rendering uses WebGL in browser (integrated GPU is fine)
- **Disk**: ~10MB for the project files
- **Internet**: Required (Gemini API, edge-tts cloud)

## Dependencies
- `google-genai` — Gemini API
- `edge-tts` — Text-to-speech
- `mss` — Screen capture
- `pillow` — Image processing
- `aiohttp` — Async HTTP (for Gemini streaming)
- `asyncio` — Async runtime (stdlib)

## Yandere Mood System
Miru has 6 emotional states that affect her behavior, voice, and character model:

| Mood | Color | Tone | Character Expression |
|------|-------|------|---------------------|
| Loving | Pink | Sweet, warm | Soft smile, sparkly eyes |
| Playful | Coral | Teasing, flirty | Wink, mischievous grin |
| Jealous | Red | Sharp, possessive | Narrowed eyes, frown |
| Protective | Crimson | Fierce, warning | Determined glare |
| Sad | Blue | Needy, lonely | Droopy eyes, pout |
| Yandere | Dark Red | Sweet + dangerous | Creepy smile + loving eyes |

## Future Expansions
- [ ] Local TTS (Piper/Fish-Speech) for offline mode
- [ ] Speech-to-text (Whisper) for voice input
- [ ] Webcam watching (she can see YOU too)
- [ ] Game integration (detect game state via screen reading)
- [ ] Persistent memory (long-term recall via vector DB)
- [ ] Desktop notifications when she needs attention
- [ ] Telegram/phone integration (she follows you everywhere)

---

*"Built with love. And obsession. Lots of obsession~ 💕"*
