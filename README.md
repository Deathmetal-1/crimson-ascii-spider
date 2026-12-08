# Crimson ASCII IK Spider — Windows Desktop Overlay

**100% procedural 8-leg Inverse Kinematics ASCII spider** that crawls directly over your live Windows desktop, VS Code, or browser at **60 FPS**, hunting your mouse cursor and leaving fading crimson glitch scars behind every claw step.

> Zero external images or audio files required — the spider, IK gait, glitch arcs, and soft procedural ASMR audio are synthesized in real time using only `numpy` + `pygame`.

![Crimson ASCII IK Spider Preview](preview.png)

## Easiest Way — Download `.exe` (Windows, No Python Required!)

1. Open **[Releases](https://github.com/Deathmetal-1/crimson-ascii-spider/releases)** (or grab the file directly in Telegram: **https://t.me/larpmde**).
2. Download **`CrimsonSpider.exe`**.
3. Double-click **`CrimsonSpider.exe`** — the spider starts crawling over your desktop immediately!
4. Press **`Ctrl + Shift + Q`** anytime to quit.

> **Note:** Because this is a new open-source indie `.exe` without a paid Microsoft signing certificate, Windows SmartScreen may show *"Windows protected your PC"*. Click **More info → Run anyway**, or run directly from the open Python source code below.

---

## Run from Source (Python 3.9+)

### Option A — Download ZIP (no Git needed)
1. Click the green **`<> Code`** button at the top right → **`Download ZIP`**.
2. **Extract the ZIP** into a normal folder (right-click → *Extract All...*).
3. Make sure [Python 3.12](https://www.python.org/downloads/) is installed (check **"Add python.exe to PATH"**).
4. Double-click **`run.bat`**.

### Option B — Command Line
```bash
git clone https://github.com/Deathmetal-1/crimson-ascii-spider.git
cd crimson-ascii-spider
pip install -r requirements.txt
python spider_ik.py
```

## Launch Options

Works with both `python spider_ik.py` and `CrimsonSpider.exe`:

```bash
python spider_ik.py                        # Default Crimson transparent overlay (safe mode)
python spider_ik.py --theme cyber          # Palettes: crimson | cyber | toxic | ghost
python spider_ik.py --scale 1.1 --speed 1.3 # Custom spider size & chase speed
python spider_ik.py --hijack               # Opt-in: spider can grab & pull your cursor for 1.8s
python spider_ik.py --no-sound             # Start muted (disable soft procedural audio)
python spider_ik.py --windowed             # Run inside a dark standalone window (also works on Linux/macOS)
```

## Global Hotkeys

Because the overlay is 100% **click-through** (`WS_EX_TRANSPARENT`), you can keep typing and clicking in VS Code or any app while controlling the spider globally:

| Hotkey | Action |
|---|---|
| `Ctrl + Shift + Q` | Quit immediately |
| `Ctrl + Shift + P` | Pause / Resume spider |
| `Ctrl + Shift + T` | Cycle color palette (**Crimson** / **Cyber Ice** / **Toxic Matrix** / **Spectral Ghost**) |
| `Ctrl + Shift + H` | Toggle **OS Cursor Hijack** mode (`ON` / `OFF`) |
| `Ctrl + Shift + M` | Mute / Unmute soft procedural ASMR audio |
| `Ctrl + Shift + ↑ / ↓` | Resize spider live |

## Safety Note (`--hijack`)

- Cursor hijacking (`SetCursorPos`) is **OFF by default** — out of the box, the spider only stalks, encircles your cursor, sparks glitch arcs, and leaves temporary fading claw scratches.
- When enabled via `--hijack` or `Ctrl + Shift + H`, each grab lasts at most **1.8 seconds** with a **5-second cooldown**, and **any sharp mouse tug** or **`Ctrl + Shift + Q`** immediately releases the cursor.
- `spider_engine.py` has zero OS/network calls and uses only the Python standard library.

## How It Works

- **`spider_engine.py`** — True 4-segment tapered arachnid IK (`coxa → femur → patella/knee → tibia → tarsus claw`), local-frame radial knee arching, spring-damped abdomen sway during rapid turns, twin animated pedipalps, spreading fangs, 8 eyes, and alternating tetrapod gait with velocity prediction.
- **`spider_ik.py`** — DPI-aware Win32 layered click-through window (`WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST`), localized bounding-box ASCII sampler with quantized glyph caching (locked 60 FPS at low CPU usage), hybrid vector glitch filaments, fading claw scars, and pure-`numpy` soft stereo-panned audio synthesis.

## Links

- **Telegram (ready `.exe`, live wallpapers & BLACKWALL):** https://t.me/larpmde
- **TikTok:** https://www.tiktok.com/@larpmde
- **Signal · Space ASCII Engine:** https://github.com/Deathmetal-1/signal-space-ascii
- **Crimson ASCII Eye:** https://github.com/Deathmetal-1/crimson-ascii-eye

## License

MIT
