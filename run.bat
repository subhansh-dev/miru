@echo off
echo.
echo  ====================================
echo   Miru - Yandere AI Companion Setup
echo  ====================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo  ERROR: Python not found! Install Python 3.10+ first.
    pause
    exit /b 1
)

:: Install core dependencies
echo  Installing core dependencies...
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo  WARNING: Some packages failed. Trying one by one...
    pip install openai edge-tts mss pillow aiohttp pyttsx3 --quiet
)

:: Check for NVIDIA GPU
echo.
echo  Checking for GPU...
python -c "import torch; print(f'  GPU: {torch.cuda.get_device_name(0)}' if torch.cuda.is_available() else '  No GPU detected')" 2>nul
if errorlevel 1 (
    echo  PyTorch not installed. RVC voice cloning needs GPU.
    echo  To enable RVC on a GPU machine:
    echo    pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
    echo    pip install rvc-python
)

:: Check for voice sample
echo.
if exist "voice_samples\*.wav" (
    echo  Voice sample found! RVC voice cloning will be active.
) else if exist "voice_samples\*.mp3" (
    echo  Voice sample found! RVC voice cloning will be active.
) else (
    echo  No voice sample in voice_samples/
    echo  Drop an anime voice clip there for RVC voice cloning.
)

:: Create config if missing
if not exist "config\api_keys.json" (
    echo.
    echo  Creating default config...
    mkdir config 2>nul
    echo {> config\api_keys.json
    echo   "cerebras_api_key": "",>> config\api_keys.json
    echo   "gemini_api_key": "",>> config\api_keys.json
    echo   "primary_provider": "cerebras",>> config\api_keys.json
    echo   "cerebras_model": "llama-3.3-70b",>> config\api_keys.json
    echo   "temperature": 0.85,>> config\api_keys.json
    echo   "max_tokens": 4096,>> config\api_keys.json
    echo   "screen_watch_interval_seconds": 30,>> config\api_keys.json
    echo   "voice": {>> config\api_keys.json
    echo     "engine": "edge-tts",>> config\api_keys.json
    echo     "voice": "en-US-AnaNeural",>> config\api_keys.json
    echo     "speed": 1.0,>> config\api_keys.json
    echo     "volume": 0.8>> config\api_keys.json
    echo   },>> config\api_keys.json
    echo   "character_viewer": {>> config\api_keys.json
    echo     "port": 5678>> config\api_keys.json
    echo   }>> config\api_keys.json
    echo }>> config\api_keys.json
    echo  Config created at config\api_keys.json
)

:: Test DNS fix
echo.
echo  Testing TTS connectivity...
python -B -c "import dns_fix; print('  DNS fix: OK')" 2>nul || echo  DNS fix: will apply at runtime

:: Run Miru
echo.
echo  ====================================
echo   Setup complete! Starting Miru...
echo  ====================================
echo.
python -B main.py
