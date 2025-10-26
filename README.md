Flappy Peekaboo (sound-controlled Flappy Bird)

What this is
- A minimal playable Flappy Bird clone controlled by microphone volume. Make a short loud sound (clap or shout) to make the bird flap.
- Falls back to keyboard control (Space) if no microphone is available.

Files
- flappy_sound.py — main playable script
- requirements.txt — Python packages required

Run (PowerShell, Windows)
1. Create and/or activate a Python environment (recommended Python 3.10 or 3.11):
   python -m venv .venv; .\.venv\Scripts\Activate.ps1
2. Install requirements:
   python -m pip install --upgrade pip
   python -m pip install -r D:\\flappypeekaboo\\requirements.txt
3. Run the game:
   python D:\\flappypeekaboo\\flappy_sound.py

Notes
- If microphone access fails, the script will fallback to controlling the bird with the Space key.
- You can press C during the game to recalibrate ambient volume (2 seconds sampling).
- If sounddevice installation fails on your system, try using a Python version supported by sounddevice (Python 3.10/3.11 recommended) or install PortAudio first.

Enjoy! Follow up with any improvements (visuals, smoothing, score persistence, difficulty tuning).
