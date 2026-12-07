"""
spider_ik.py — Crimson ASCII IK Spider (Windows Transparent Desktop Overlay @ 60 FPS)

Runs a procedural 8-leg Inverse Kinematics ASCII arachnid directly on top of your live
Windows desktop & applications (VS Code, browser, games in borderless mode).
100% click-through, DPI-aware, zero external image/audio assets required.

Quick Start:
    pip install -r requirements.txt
    python spider_ik.py

Optional Flags:
    --theme crimson|cyber|toxic|ghost   Color palette (default: crimson)
    --scale 0.85                        Spider size multiplier (0.35 .. 2.0)
    --speed 1.0                         Movement speed multiplier (0.4 .. 2.5)
    --hijack                            Enable OS cursor grab (opt-in, auto-releases on mouse tug)
    --no-sound                          Disable soft procedural ASMR footstep/shimmer audio
    --windowed                          Run inside a normal dark window instead of desktop overlay

Global Hotkeys (work even while overlay is click-through):
    Ctrl + Shift + Q          Quit immediately
    Ctrl + Shift + P          Pause / Resume spider
    Ctrl + Shift + T          Cycle color theme
    Ctrl + Shift + H          Toggle OS cursor hijack mode (ON/OFF)
    Ctrl + Shift + M          Mute / Unmute soft procedural audio
    Ctrl + Shift + Up / Down  Resize spider live
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import math
import os
import random
import sys
import time
from typing import Dict, List, Optional, Tuple

import numpy as np
import pygame

from spider_engine import ArachnidIKSpider, clamp, lerp

IS_WINDOWS = sys.platform == "win32"

# Color-key used for Windows layered transparency (RGB(1, 0, 1) -> invisible click-through)
CHROMA_KEY = (1, 0, 1)
CHROMA_KEY_BGR = (CHROMA_KEY[2] << 16) | (CHROMA_KEY[1] << 8) | CHROMA_KEY[0]

# ASCII luminance ramp & glitch fragments
RAMP = " .,:;-~=+*#%@"
GLITCH_CHARS = "#@%!*?/\\0xE+&~^[]"


# ---------------------------------------------------------------------------
# Color Themes
# ---------------------------------------------------------------------------
THEMES: Dict[str, dict] = {
    "crimson": {
        "name": "CRIMSON",
        "accent": (255, 34, 52),
        "accent_dim": (175, 22, 36),
        "accent_dark": (108, 14, 24),
        "abdomen_core": (48, 10, 18),
        "chitin": (240, 238, 250),
        "chitin_mid": (200, 196, 216),
        "spark": (255, 130, 142),
        "eye_core": (255, 244, 248),
        "glitch_alt": (255, 68, 82),
    },
    "cyber": {
        "name": "CYBER ICE",
        "accent": (38, 212, 255),
        "accent_dim": (20, 132, 188),
        "accent_dark": (12, 62, 102),
        "abdomen_core": (10, 28, 48),
        "chitin": (232, 248, 255),
        "chitin_mid": (178, 218, 238),
        "spark": (150, 242, 255),
        "eye_core": (245, 252, 255),
        "glitch_alt": (92, 168, 255),
    },
    "toxic": {
        "name": "TOXIC MATRIX",
        "accent": (46, 255, 108),
        "accent_dim": (24, 165, 68),
        "accent_dark": (14, 82, 36),
        "abdomen_core": (10, 36, 18),
        "chitin": (228, 255, 234),
        "chitin_mid": (172, 222, 186),
        "spark": (165, 255, 190),
        "eye_core": (245, 255, 248),
        "glitch_alt": (118, 255, 64),
    },
    "ghost": {
        "name": "SPECTRAL GHOST",
        "accent": (196, 118, 255),
        "accent_dim": (126, 74, 196),
        "accent_dark": (64, 34, 112),
        "abdomen_core": (28, 16, 52),
        "chitin": (246, 244, 255),
        "chitin_mid": (206, 198, 228),
        "spark": (232, 195, 255),
        "eye_core": (255, 250, 255),
        "glitch_alt": (255, 128, 224),
    },
}
THEME_ORDER = ["crimson", "cyber", "toxic", "ghost"]


# ---------------------------------------------------------------------------
# Win32 Transparent Click-Through Overlay & Global Input Helpers
# ---------------------------------------------------------------------------
class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def enable_windows_dpi_awareness():
    if not IS_WINDOWS:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-Monitor DPI Aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_desktop_bounds() -> Tuple[int, int, int, int]:
    if IS_WINDOWS:
        u32 = ctypes.windll.user32
        return tuple(int(u32.GetSystemMetrics(metric)) for metric in (76, 77, 78, 79))
    info = pygame.display.Info()
    return 0, 0, max(1280, info.current_w), max(720, info.current_h)


def get_global_cursor_pos() -> Tuple[float, float]:
    if IS_WINDOWS:
        pt = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        return float(pt.x), float(pt.y)
    mx, my = pygame.mouse.get_pos()
    return float(mx), float(my)


def set_global_cursor_pos(x: float, y: float):
    if IS_WINDOWS:
        ctypes.windll.user32.SetCursorPos(int(x), int(y))


def is_vk_down(vk: int) -> bool:
    if not IS_WINDOWS:
        return False
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def make_window_transparent_overlay(hwnd: int, x: int, y: int, w: int, h: int):
    """Applies WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW with chroma key."""
    if not IS_WINDOWS:
        return
    u32 = ctypes.windll.user32
    GWL_EXSTYLE = -20
    WS_EX_LAYERED = 0x00080000
    WS_EX_TRANSPARENT = 0x00000020
    WS_EX_TOOLWINDOW = 0x00000080
    WS_EX_NOACTIVATE = 0x08000000
    LWA_COLORKEY = 0x00000001
    HWND_TOPMOST = -1
    SWP_SHOWWINDOW = 0x0040
    SWP_NOACTIVATE = 0x0010

    # HWND_TOPMOST (-1) must be passed as a pointer-sized handle on Win64.
    u32.SetWindowPos.argtypes = (wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, wt.UINT)
    ex_style = u32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    ex_style |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
    u32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style)
    u32.SetLayeredWindowAttributes(hwnd, wt.DWORD(CHROMA_KEY_BGR), wt.BYTE(255), wt.DWORD(LWA_COLORKEY))
    if not u32.SetWindowPos(hwnd, HWND_TOPMOST, int(x), int(y), int(w), int(h), SWP_SHOWWINDOW | SWP_NOACTIVATE):
        raise ctypes.WinError()


def powershell_is_active(overlay_hwnd: int, launch_hwnd: int) -> bool:
    """Recognize PowerShell in a console or a Windows Terminal tab."""
    u32 = ctypes.windll.user32
    u32.GetForegroundWindow.restype = wt.HWND
    foreground = u32.GetForegroundWindow()
    if not foreground or foreground == overlay_hwnd:
        return False
    if launch_hwnd and foreground == launch_hwnd:
        return True
    window_class = ctypes.create_unicode_buffer(256)
    u32.GetClassNameW(foreground, window_class, len(window_class))
    if window_class.value not in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS"):
        return False
    title = ctypes.create_unicode_buffer(512)
    u32.GetWindowTextW(foreground, title, len(title))
    return "powershell" in title.value.lower() or "pwsh" in title.value.lower()


def set_overlay_visible(hwnd: int, visible: bool):
    u32 = ctypes.windll.user32
    if bool(u32.IsWindowVisible(hwnd)) != visible:
        u32.ShowWindow(hwnd, 4 if visible else 0)  # SW_SHOWNOACTIVATE / SW_HIDE


def maintain_overlay(hwnd: int):
    """Recover from minimization or a lost topmost flag without taking focus."""
    u32 = ctypes.windll.user32
    GWL_EXSTYLE, WS_EX_TOPMOST = -20, 0x00000008
    HWND_TOPMOST, SW_SHOWNOACTIVATE = -1, 4
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 1, 2, 0x10
    minimized = u32.IsIconic(hwnd)
    if minimized:
        u32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
    if minimized or not (u32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TOPMOST):
        u32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                         SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)


# ---------------------------------------------------------------------------
# Ultra-Soft Procedural ASMR Audio Engine (Zero Harsh Bitcrush, Numpy-Only)
# ---------------------------------------------------------------------------
class SoftAudioEngine:
    """
    Synthesizes quiet, warm, organic micro-taps and a soft low velvet shimmer on grab.
    Zero external WAV files and zero harsh high-frequency crackling.
    """

    def __init__(self, enabled: bool = True):
        self.enabled = False
        self.muted = not enabled
        self.tap_sounds: List[pygame.mixer.Sound] = []
        self.grab_sound: Optional[pygame.mixer.Sound] = None
        self.last_tap_t = 0.0

        try:
            pygame.mixer.pre_init(44100, -16, 2, 512)
            pygame.mixer.init()
            self._build_sounds()
            self.enabled = True
        except Exception:
            self.enabled = False

    def _soft_lowpass(self, x: np.ndarray, alpha: float) -> np.ndarray:
        """Simple 1-pole smooth low-pass filter (pure numpy, silky warm tone)."""
        y = np.empty_like(x)
        acc = 0.0
        for i in range(len(x)):
            acc += alpha * (x[i] - acc)
            y[i] = acc
        return y

    def _make_sound(self, mono: np.ndarray) -> pygame.mixer.Sound:
        peak = float(np.max(np.abs(mono))) + 1e-6
        pcm = (np.clip(mono / peak, -1.0, 1.0) * 30000.0).astype(np.int16)
        stereo = np.column_stack((pcm, pcm))
        return pygame.sndarray.make_sound(np.ascontiguousarray(stereo))

    def _build_sounds(self):
        sr = 44100
        rng = np.random.default_rng(42)

        # 6 subtly varied warm wooden/organic ASMR footstep ticks
        base_freqs = [420.0, 485.0, 540.0, 610.0, 460.0, 575.0]
        for f0 in base_freqs:
            n = int(sr * 0.028)
            tt = np.arange(n, dtype=np.float32) / sr
            # Smooth 2.5ms raised-cosine attack eliminates any digital click/pop!
            atk = np.minimum(1.0, 0.5 - 0.5 * np.cos(math.pi * np.minimum(1.0, tt / 0.0025)))
            # Soft damped warm body resonance + subtle brushed air
            body = np.sin(2.0 * math.pi * f0 * tt * np.exp(-tt * 18.0)) * np.exp(-tt * 185.0)
            brush = self._soft_lowpass(rng.standard_normal(n).astype(np.float32), 0.14) * np.exp(-tt * 240.0) * 0.28
            sig = self._soft_lowpass((body + brush) * atk, 0.24)
            self.tap_sounds.append(self._make_sound(sig))

        # Soft velvety sub-thrum when clamping cursor (pleasant low harmonic swell, never jarring!)
        n_g = int(sr * 0.26)
        tt = np.arange(n_g, dtype=np.float32) / sr
        atk_g = np.minimum(1.0, tt / 0.015)
        f_g = 96.0 * np.exp(-tt * 4.5) + 48.0
        ph_g = 2.0 * math.pi * np.cumsum(f_g) / sr
        sub = np.sin(ph_g) * np.exp(-tt * 8.0) * atk_g * 0.85
        hum = np.sin(ph_g * 2.0) * np.exp(-tt * 12.0) * atk_g * 0.18
        self.grab_sound = self._make_sound(sub + hum)

    def play_step(self, now: float, pan: float, intensity: float, leg_idx: int):
        if not self.enabled or self.muted or not self.tap_sounds:
            return
        # Gentle rate-limiter (max ~12 soft ticks/sec -> zero static buildup!)
        if (now - self.last_tap_t) < 0.082:
            return
        self.last_tap_t = now
        snd = self.tap_sounds[leg_idx % len(self.tap_sounds)]
        ch = snd.play()
        if ch is not None:
            vol = clamp(0.08 + 0.09 * intensity, 0.05, 0.17)
            p = clamp(pan, -0.85, 0.85)
            l_vol = vol * math.cos((p + 1.0) * 0.25 * math.pi)
            r_vol = vol * math.sin((p + 1.0) * 0.25 * math.pi)
            ch.set_volume(l_vol, r_vol)

    def play_grab(self, pan: float):
        if not self.enabled or self.muted or self.grab_sound is None:
            return
        ch = self.grab_sound.play()
        if ch is not None:
            vol = 0.22
            p = clamp(pan, -0.7, 0.7)
            ch.set_volume(
                vol * math.cos((p + 1.0) * 0.25 * math.pi),
                vol * math.sin((p + 1.0) * 0.25 * math.pi),
            )


# ---------------------------------------------------------------------------
# Fast Real-Time Hybrid ASCII + Glitch Tendrils Overlay Renderer
# ---------------------------------------------------------------------------
def draw_tapered_seg_pg(
    surf: pygame.Surface,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    r0: float,
    r1: float,
    color: Tuple[int, int, int],
):
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    ln = math.hypot(dx, dy)
    if ln < 0.5:
        return
    px, py = -dy / ln, dx / ln
    poly = [
        (p0[0] + px * r0, p0[1] + py * r0),
        (p1[0] + px * r1, p1[1] + py * r1),
        (p1[0] - px * r1, p1[1] - py * r1),
        (p0[0] - px * r0, p0[1] - py * r0),
    ]
    pygame.draw.polygon(surf, color, poly)


class HybridSpiderRenderer:
    """
    Renders the v2 volumetric ASCII spider + sharp glitch filaments + fading desktop scars
    at locked 60 FPS using a localized bounding-box ASCII sampler + quantized glyph cache.
    """

    def __init__(self, cell_w: int = 6, cell_h: int = 9):
        self.cell_w = cell_w
        self.cell_h = cell_h
        self.font_ascii = pygame.font.SysFont("consolas", cell_h, bold=True)
        self.font_glitch = pygame.font.SysFont("consolas", 15, bold=True)
        self.font_hud = pygame.font.SysFont("segoeui", 16, bold=True)
        self._glyph_cache: Dict[Tuple[str, Tuple[int, int, int]], pygame.Surface] = {}
        self.scars: List[dict] = []
        self.slivers: List[dict] = []

    def _get_glyph(self, ch: str, col: Tuple[int, int, int]) -> pygame.Surface:
        # Quantize color to step 16 for blazing fast cache hit rate (>99%!)
        qcol = (
            max(8, (col[0] >> 4) << 4),
            max(8, (col[1] >> 4) << 4),
            max(8, (col[2] >> 4) << 4),
        )
        key = (ch, qcol)
        surf = self._glyph_cache.get(key)
        if surf is None:
            if len(self._glyph_cache) > 4096:
                self._glyph_cache.clear()
            surf = self.font_ascii.render(ch, False, qcol)
            self._glyph_cache[key] = surf
        return surf

    def add_claw_scar(self, x: float, y: float, intensity: float):
        ang = random.uniform(0.0, math.tau)
        self.scars.append({
            "x": x,
            "y": y,
            "ang": ang,
            "len": random.uniform(14.0, 32.0) * (0.7 + 0.5 * intensity),
            "life": 2.4,
            "max_life": 2.4,
            "glyph": random.choice(GLITCH_CHARS),
            "gx": x + random.uniform(-16.0, 16.0),
            "gy": y + random.uniform(-14.0, 14.0),
        })
        if len(self.scars) > 75:
            self.scars.pop(0)

        if intensity > 0.65 and random.random() < 0.35:
            self.slivers.append({
                "x": x + random.uniform(-65.0, 20.0),
                "y": y + random.uniform(-20.0, 20.0),
                "w": random.uniform(45.0, 145.0),
                "h": random.randint(2, 4),
                "life": random.uniform(0.18, 0.55),
                "max_life": 0.55,
            })
            if len(self.slivers) > 28:
                self.slivers.pop(0)

    def update_trails(self, dt: float):
        self.scars = [s for s in self.scars if (s.update({"life": s["life"] - dt}) or True) and s["life"] > 0]
        self.slivers = [b for b in self.slivers if (b.update({"life": b["life"] - dt}) or True) and b["life"] > 0]

    def _draw_glitch_arc(
        self,
        surf: pygame.Surface,
        p0: Tuple[float, float],
        p1: Tuple[float, float],
        col: Tuple[int, int, int],
        segs: int = 5,
        amp: float = 7.0,
        width: int = 1,
    ):
        pts = [p0]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy) + 1e-6
        px, py = -dy / ln, dx / ln
        for i in range(1, segs):
            u = i / float(segs)
            off = random.uniform(-amp, amp) * math.sin(u * math.pi)
            pts.append((p0[0] + dx * u + px * off, p0[1] + dy * u + py * off))
        pts.append(p1)
        pygame.draw.lines(surf, col, False, pts, width)

    def render(
        self,
        screen: pygame.Surface,
        geom: dict,
        theme: dict,
        cursor_pos: Tuple[float, float],
        grabbed: bool,
        hud_msg: str = "",
        hud_alpha: float = 0.0,
    ):
        W, H = screen.get_size()
        acc = theme["accent"]
        acc_dim = theme["accent_dim"]
        acc_dark = theme["accent_dark"]
        ab_core = theme["abdomen_core"]
        chitin = theme["chitin"]
        chitin_mid = theme["chitin_mid"]
        spark = theme["spark"]
        eye_core = theme["eye_core"]

        # 1) Draw fading desktop claw scars, glitch glyphs & scanline slivers
        for sc in self.scars:
            k = clamp(sc["life"] / sc["max_life"])
            col_line = (
                max(8, int(acc[0] * k * 0.85)),
                max(4, int(acc[1] * k * 0.85)),
                max(6, int(acc[2] * k * 0.85)),
            )
            ca, sa = math.cos(sc["ang"]), math.sin(sc["ang"])
            hl = sc["len"] * 0.5
            p1 = (sc["x"] - ca * hl, sc["y"] - sa * hl)
            p2 = (sc["x"] + ca * hl, sc["y"] + sa * hl)
            pygame.draw.line(screen, col_line, p1, p2, 2 if k > 0.5 else 1)
            if k > 0.25:
                gl = self.font_glitch.render(sc["glyph"], False, col_line)
                screen.blit(gl, (int(sc["gx"]), int(sc["gy"])))

        for sl in self.slivers:
            k = clamp(sl["life"] / sl["max_life"])
            c_sl = (
                max(10, int(acc[0] * k)),
                max(6, int(acc[1] * k)),
                max(8, int(acc[2] * k)),
            )
            pygame.draw.rect(screen, c_sl, pygame.Rect(int(sl["x"]), int(sl["y"]), int(sl["w"]), sl["h"]))

        # 2) Compute tight screen-aligned bounding box around spider for blazing-fast ASCII sampling
        all_pts = [geom["abdomen"], geom["thorax"], geom["head"]]
        for lg in geom["legs"]:
            all_pts.extend((lg["knee"], lg["ankle"], lg["tip"]))
        s = geom["scale"]
        pad = int(78 * s)
        min_x = max(0, int(min(p[0] for p in all_pts)) - pad)
        min_y = max(0, int(min(p[1] for p in all_pts)) - pad)
        max_x = min(W, int(max(p[0] for p in all_pts)) + pad)
        max_y = min(H, int(max(p[1] for p in all_pts)) + pad)

        # Snap to global ASCII cell grid so characters never swim/shimmer as the spider moves!
        cw, ch = self.cell_w, self.cell_h
        ox = (min_x // cw) * cw
        oy = (min_y // ch) * ch
        cols = max(1, (max_x - ox + cw - 1) // cw)
        rows = max(1, (max_y - oy + ch - 1) // ch)
        if cols <= 1 or rows <= 1:
            return

        # Render volumetric tapered spider onto 2x supersampled grid surface
        gw, gh = cols * 2, rows * 2
        sx = gw / float(cols * cw)
        sy = gh / float(rows * ch)

        def gs(pt: Tuple[float, float]) -> Tuple[float, float]:
            return ((pt[0] - ox) * sx, (pt[1] - oy) * sy)

        map_surf = pygame.Surface((gw, gh))
        map_surf.fill((0, 0, 0))

        # Sleek tapered 4-segment arachnid legs (calibrated for crisp 6x9 ASCII cells!)
        for lg in geom["legs"]:
            r = gs(lg["root"])
            cx = gs(lg["coxa"])
            k = gs(lg["knee"])
            a = gs(lg["ankle"])
            tip = gs(lg["tip"])
            ws = lg["width_scale"] * s

            draw_tapered_seg_pg(map_surf, r, cx, 2.3 * ws, 1.9 * ws, acc_dim)
            draw_tapered_seg_pg(map_surf, r, cx, 1.2 * ws, 1.0 * ws, chitin_mid)

            draw_tapered_seg_pg(map_surf, cx, k, 2.4 * ws, 1.6 * ws, acc_dim)
            draw_tapered_seg_pg(map_surf, cx, k, 1.4 * ws, 0.9 * ws, chitin)

            draw_tapered_seg_pg(map_surf, k, a, 1.8 * ws, 1.1 * ws, acc_dim)
            draw_tapered_seg_pg(map_surf, k, a, 0.95 * ws, 0.55 * ws, chitin_mid)

            draw_tapered_seg_pg(map_surf, a, tip, 1.25 * ws, 0.45 * ws, acc)

            pygame.draw.circle(map_surf, acc, (int(k[0]), int(k[1])), max(2, int(1.9 * ws)))
            pygame.draw.circle(map_surf, eye_core, (int(k[0]), int(k[1])), max(1, int(0.85 * ws)))
            fl = lg["impact_flash"]
            tr = max(1, int((1.3 + fl * 1.2) * ws))
            pygame.draw.circle(map_surf, spark if fl > 0.35 else acc, (int(tip[0]), int(tip[1])), tr)

        def body_poly(center, heading, rx, ry, n=22):
            ch_v, sh_v = math.cos(heading), math.sin(heading)
            pts = []
            for i in range(n):
                ang = math.tau * i / n
                lx, ly = math.cos(ang) * rx, math.sin(ang) * ry
                wx = center[0] + (lx * ch_v - ly * sh_v)
                wy = center[1] + (lx * sh_v + ly * ch_v)
                pts.append(gs((wx, wy)))
            return pts

        h_th = geom["heading"]
        h_ab = geom["abdomen_heading"]

        # Waist + Volumetric Abdomen + High-Contrast Black Widow Hourglass
        pygame.draw.polygon(map_surf, acc_dim, body_poly(geom["waist"], h_th, 13 * s, 10 * s, 12))
        ab_outer = body_poly(geom["abdomen"], h_ab, 52 * s, 38 * s)
        pygame.draw.polygon(map_surf, acc_dim, ab_outer)
        pygame.draw.polygon(map_surf, acc, ab_outer, 2)
        pygame.draw.polygon(map_surf, acc_dark, body_poly(geom["abdomen"], h_ab, 40 * s, 28 * s))

        ef, eb = geom["emblem"]
        p_mid = ((ef[0] + eb[0]) * 0.5, (ef[1] + eb[1]) * 0.5)
        c_ab, s_ab = math.cos(h_ab), math.sin(h_ab)
        perp_x, perp_y = -s_ab * 16 * s, c_ab * 16 * s
        pygame.draw.polygon(map_surf, acc, [gs(p_mid), gs((ef[0] + perp_x, ef[1] + perp_y)), gs((ef[0] - perp_x, ef[1] - perp_y))])
        pygame.draw.polygon(map_surf, acc, [gs(p_mid), gs((eb[0] + perp_x, eb[1] + perp_y)), gs((eb[0] - perp_x, eb[1] - perp_y))])

        # Cephalothorax + Head + Pedipalps + Fangs + 8 Eyes
        th_outer = body_poly(geom["thorax"], h_th, 32 * s, 25 * s)
        pygame.draw.polygon(map_surf, acc_dim, th_outer)
        pygame.draw.polygon(map_surf, acc, th_outer, 1)
        pygame.draw.polygon(map_surf, chitin_mid, body_poly(geom["thorax"], h_th, 25 * s, 19 * s))
        pygame.draw.polygon(map_surf, chitin, body_poly(geom["thorax"], h_th, 15 * s, 11 * s))
        pygame.draw.polygon(map_surf, chitin_mid, body_poly(geom["head"], h_th, 18 * s, 16 * s))

        for p0, p1, p2, p3 in geom["pedipalps"]:
            draw_tapered_seg_pg(map_surf, gs(p0), gs(p1), 1.9 * s, 1.3 * s, chitin_mid)
            draw_tapered_seg_pg(map_surf, gs(p1), gs(p2), 1.4 * s, 0.9 * s, acc)
            draw_tapered_seg_pg(map_surf, gs(p2), gs(p3), 0.9 * s, 0.4 * s, spark)

        for fb, fm, ft in geom["fangs"]:
            draw_tapered_seg_pg(map_surf, gs(fb), gs(fm), 2.0 * s, 1.2 * s, acc)
            draw_tapered_seg_pg(map_surf, gs(fm), gs(ft), 1.2 * s, 0.4 * s, spark)

        for ept, er in geom["eyes"]:
            ge = gs(ept)
            re = max(2, int(er * sx * 1.35))
            pygame.draw.circle(map_surf, acc, (int(ge[0]), int(ge[1])), re)
            pygame.draw.circle(map_surf, eye_core, (int(ge[0]), int(ge[1])), max(1, re // 2))

        # Vectorized 2x2 downsample -> (rows, cols, 3) float32
        arr = pygame.surfarray.array3d(map_surf).transpose(1, 0, 2).astype(np.float32)
        grid = arr.reshape(rows, 2, cols, 2, 3).mean(axis=(1, 3))
        lum = (0.299 * grid[..., 0] + 0.587 * grid[..., 1] + 0.114 * grid[..., 2]) / 255.0

        ys, xs = np.where(lum > 0.055)
        n_ramp = len(RAMP)
        for gy, gx in zip(ys.tolist(), xs.tolist()):
            lv = float(lum[gy, gx])
            idx = min(n_ramp - 1, max(1, int((lv ** 0.82) * n_ramp * 1.15)))
            r = min(255, int(grid[gy, gx, 0] * 1.35))
            g = min(255, int(grid[gy, gx, 1] * 1.35))
            b = min(255, int(grid[gy, gx, 2] * 1.35))
            # Avoid accidentally hitting chroma key (1, 0, 1)
            if r < 10 and g < 10 and b < 10:
                continue
            glyph_surf = self._get_glyph(RAMP[idx], (r, g, b))
            screen.blit(glyph_surf, (ox + gx * cw, oy + gy * ch))

        # 3) Hybrid Vector Layer: Sharp knee spines, kinetic threads & capture glitch arcs!
        aggro = geom["aggro"]
        legs = geom["legs"]
        for lg in legs:
            k, a, tip = lg["knee"], lg["ankle"], lg["tip"]
            pygame.draw.lines(screen, acc_dim, False, [k, a, tip], 1)
            # Razor tibia spine
            mid_ka = (lerp(k[0], a[0], 0.45), lerp(k[1], a[1], 0.45))
            sp_ang = math.atan2(a[1] - k[1], a[0] - k[0]) + lg["side"] * 0.72
            pygame.draw.line(
                screen,
                acc,
                mid_ka,
                (mid_ka[0] + math.cos(sp_ang) * 12 * s, mid_ka[1] + math.sin(sp_ang) * 12 * s),
                2,
            )
            if lg["impact_flash"] > 0.25 or (aggro > 0.72 and random.random() < 0.24):
                self._draw_glitch_arc(screen, k, tip, acc, segs=5, amp=7.5 * s, width=1)

        # Fine bio-glitch filaments between knees
        for pa, pb in ((0, 2), (2, 4), (4, 6), (1, 3), (3, 5), (5, 7)):
            if aggro > 0.35 and random.random() < (0.22 + 0.35 * aggro):
                self._draw_glitch_arc(screen, legs[pa]["knee"], legs[pb]["knee"], acc_dim, segs=4, amp=4.5 * s, width=1)

        # Intense hijack arcs when spider clamps onto cursor!
        if grabbed:
            for fang in geom["fangs"]:
                self._draw_glitch_arc(screen, fang[2], cursor_pos, acc, segs=5, amp=9.0, width=2)
            self._draw_glitch_arc(screen, legs[0]["tip"], cursor_pos, spark, segs=4, amp=5.0, width=1)
            self._draw_glitch_arc(screen, legs[1]["tip"], cursor_pos, spark, segs=4, amp=5.0, width=1)

        # Crisp eye pinpoints
        for idx_e, (ept, _) in enumerate(geom["eyes"]):
            if idx_e < 2:
                pygame.draw.circle(screen, acc, (int(ept[0]), int(ept[1])), max(3, int(4.0 * s)))
                pygame.draw.circle(screen, eye_core, (int(ept[0]), int(ept[1])), max(1, int(1.8 * s)))

        # 4) Subtle temporary HUD toast (only shown briefly on startup or hotkey press)
        if hud_msg and hud_alpha > 0.05:
            txt = self.font_hud.render(hud_msg, True, chitin)
            tw, th = txt.get_size()
            bw, bh = tw + 30, th + 16
            bx, by = (W - bw) // 2, H - 110
            pygame.draw.rect(screen, (14, 14, 18), (bx, by, bw, bh), border_radius=8)
            pygame.draw.rect(screen, acc, (bx, by, bw, bh), width=1, border_radius=8)
            screen.blit(txt, (bx + 15, by + 8))


# ---------------------------------------------------------------------------
# Main Application Loop
# ---------------------------------------------------------------------------
def parse_args():
    ap = argparse.ArgumentParser(description="Crimson ASCII IK Spider — Windows Transparent Desktop Overlay")
    ap.add_argument("--theme", choices=THEME_ORDER, default="crimson", help="Color theme (default: crimson)")
    ap.add_argument("--scale", type=float, default=0.88, help="Spider scale 0.35..2.0 (default: 0.88)")
    ap.add_argument("--speed", type=float, default=1.0, help="Movement speed multiplier 0.4..2.5 (default: 1.0)")
    ap.add_argument("--hijack", action="store_true", help="Enable opt-in OS cursor grab (safe auto-release)")
    ap.add_argument("--no-sound", action="store_true", help="Start muted (disable soft procedural audio)")
    ap.add_argument("--windowed", action="store_true", help="Run in a regular dark window instead of desktop overlay")
    ap.add_argument("--powershell-only", action="store_true", help="Show overlay only while PowerShell is the active window")
    return ap.parse_args()


def main():
    args = parse_args()
    launch_hwnd = 0
    if IS_WINDOWS and args.powershell_only:
        ctypes.windll.user32.GetForegroundWindow.restype = wt.HWND
        launch_hwnd = ctypes.windll.user32.GetForegroundWindow()
    enable_windows_dpi_awareness()

    use_overlay = IS_WINDOWS and (not args.windowed)
    if use_overlay:
        desktop_x, desktop_y, W, H = get_desktop_bounds()
        os.environ["SDL_VIDEO_WINDOW_POS"] = f"{desktop_x},{desktop_y}"
    else:
        desktop_x, desktop_y = 0, 0
        os.environ["SDL_VIDEO_WINDOW_POS"] = "0,0"
    if use_overlay:
        os.environ["SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS"] = "0"
    pygame.init()

    if use_overlay:
        screen = pygame.display.set_mode((W, H), pygame.NOFRAME)
        hwnd = pygame.display.get_wm_info()["window"]
        make_window_transparent_overlay(hwnd, desktop_x, desktop_y, W, H)
        if args.powershell_only:
            set_overlay_visible(hwnd, False)
    else:
        W, H = 1280, 720
        screen = pygame.display.set_mode((W, H))

    pygame.display.set_caption("Crimson ASCII Spider (Ctrl+Shift+Q to quit)")
    clock = pygame.time.Clock()

    audio = SoftAudioEngine(enabled=not args.no_sound)
    renderer = HybridSpiderRenderer(cell_w=6, cell_h=9)
    spider = ArachnidIKSpider(x=W * 0.25, y=H * 0.65, scale=clamp(args.scale, 0.35, 2.0), heading=-0.4)

    theme_idx = THEME_ORDER.index(args.theme)
    speed_mult = clamp(args.speed, 0.4, 2.5)
    hijack_enabled = bool(args.hijack)
    paused = False

    # Hijack state machine (with triple-layer safety release!)
    hijacking = False
    hijack_timer = 0.0
    hijack_cooldown = 0.0
    hijack_drag_dir = (0.0, 1.0)
    last_set_cursor: Optional[Tuple[float, float]] = None

    # Hotkey edge-detection state
    prev_keys: Dict[str, bool] = {}

    def key_pressed_once(name: str, active: bool) -> bool:
        was = prev_keys.get(name, False)
        prev_keys[name] = active
        return active and not was

    hud_msg = "CRIMSON SPIDER ACTIVE  |  Ctrl+Shift+Q Quit  |  Ctrl+Shift+T Theme  |  Ctrl+Shift+H Hijack"
    hud_timer = 4.2

    def show_hud(msg: str, dur: float = 2.2):
        nonlocal hud_msg, hud_timer
        hud_msg = msg
        hud_timer = dur

    # Virtual key codes for Windows global hotkeys
    VK_CONTROL = 0x11
    VK_SHIFT = 0x10
    VK_Q = 0x51
    VK_P = 0x50
    VK_T = 0x54
    VK_H = 0x48
    VK_M = 0x4D
    VK_UP = 0x26
    VK_DOWN = 0x28

    next_overlay_check = 0.0
    running = True
    while running:
        dt = min(0.05, clock.tick(60) / 1000.0)
        now = time.perf_counter()

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key == pygame.K_t:
                    theme_idx = (theme_idx + 1) % len(THEME_ORDER)
                    show_hud(f"THEME: {THEMES[THEME_ORDER[theme_idx]]['name']}")
                elif ev.key == pygame.K_m:
                    audio.muted = not audio.muted
                    show_hud("AUDIO: MUTED" if audio.muted else "AUDIO: ON (SOFT)")
                elif ev.key == pygame.K_h:
                    hijack_enabled = not hijack_enabled
                    hijacking = False
                    show_hud("CURSOR HIJACK: ON (Tug mouse to escape!)" if hijack_enabled else "CURSOR HIJACK: OFF")
                elif ev.key == pygame.K_p or ev.key == pygame.K_SPACE:
                    paused = not paused
                    show_hud("PAUSED" if paused else "RESUMED")

        if use_overlay and now >= next_overlay_check:
            visible = not args.powershell_only or powershell_is_active(hwnd, launch_hwnd)
            set_overlay_visible(hwnd, visible)
            if visible:
                maintain_overlay(hwnd)
            next_overlay_check = now + 0.10

        # Global hotkeys (Ctrl + Shift + ...) work even when overlay is click-through!
        if IS_WINDOWS:
            mod = is_vk_down(VK_CONTROL) and is_vk_down(VK_SHIFT)
            if key_pressed_once("quit", mod and is_vk_down(VK_Q)):
                running = False
            if key_pressed_once("pause", mod and is_vk_down(VK_P)):
                paused = not paused
                hijacking = False
                show_hud("SPIDER PAUSED" if paused else "SPIDER RESUMED")
            if key_pressed_once("theme", mod and is_vk_down(VK_T)):
                theme_idx = (theme_idx + 1) % len(THEME_ORDER)
                show_hud(f"THEME: {THEMES[THEME_ORDER[theme_idx]]['name']}")
            if key_pressed_once("hijack", mod and is_vk_down(VK_H)):
                hijack_enabled = not hijack_enabled
                hijacking = False
                show_hud("CURSOR HIJACK: ON (Tug mouse to escape!)" if hijack_enabled else "CURSOR HIJACK: OFF")
            if key_pressed_once("mute", mod and is_vk_down(VK_M)):
                audio.muted = not audio.muted
                show_hud("AUDIO: MUTED" if audio.muted else "AUDIO: SOFT ASMR ON")
            if key_pressed_once("up", mod and is_vk_down(VK_UP)):
                spider.set_scale(spider.scale + 0.12)
                show_hud(f"SCALE: {spider.scale:.2f}x")
            if key_pressed_once("down", mod and is_vk_down(VK_DOWN)):
                spider.set_scale(spider.scale - 0.12)
                show_hud(f"SCALE: {spider.scale:.2f}x")

        if hud_timer > 0.0:
            hud_timer = max(0.0, hud_timer - dt)

        mx, my = get_global_cursor_pos() if use_overlay else pygame.mouse.get_pos()
        mx, my = float(mx - desktop_x), float(my - desktop_y)

        if not paused:
            hijack_cooldown = max(0.0, hijack_cooldown - dt)
            dist = math.hypot(mx - spider.x, my - spider.y)
            aggro = clamp(1.0 - dist / (620.0 * spider.scale), 0.15, 1.0)

            # Hunting behavior: stalk -> orbit/pounce -> optional safe cursor hijack
            grab_amt = 0.0
            crouch = 0.0
            force_h = None

            if hijacking:
                # Safety escape #1: if user tugs mouse away (>95px from where spider placed it), release immediately!
                if last_set_cursor is not None and math.hypot(mx - last_set_cursor[0], my - last_set_cursor[1]) > 95.0:
                    hijacking = False
                    hijack_cooldown = 4.5
                    last_set_cursor = None
                    show_hud("CURSOR ESCAPED!", 1.2)
                else:
                    hijack_timer += dt
                    grab_amt = 1.0
                    # Drag cursor gently toward screen edge for max 1.8s, then release cleanly
                    drag_spd = 360.0 * speed_mult
                    target = (
                        clamp(spider.x + hijack_drag_dir[0] * drag_spd * 0.5, 80.0, W - 80.0),
                        clamp(spider.y + hijack_drag_dir[1] * drag_spd * 0.5, 80.0, H - 80.0),
                    )
                    max_spd = drag_spd
                    if hijack_timer >= 1.80:
                        hijacking = False
                        hijack_cooldown = 5.0
                        last_set_cursor = None
            else:
                # Keep respectful predatory stance slightly behind cursor when close
                stand_off = 68.0 * spider.scale
                if dist > stand_off:
                    ux, uy = (mx - spider.x) / (dist + 1e-6), (my - spider.y) / (dist + 1e-6)
                    target = (mx - ux * stand_off * 0.72, my - uy * stand_off * 0.72)
                else:
                    target = (spider.x, spider.y)

                if dist < 115.0 * spider.scale:
                    grab_amt = clamp(1.0 - dist / (115.0 * spider.scale))
                    # Trigger opt-in OS cursor hijack if enabled & off cooldown
                    if hijack_enabled and use_overlay and hijack_cooldown <= 0.0 and dist < 85.0 * spider.scale:
                        hijacking = True
                        hijack_timer = 0.0
                        ang = random.uniform(0.0, math.tau)
                        hijack_drag_dir = (math.cos(ang), math.sin(ang))
                        pan_g = clamp((spider.x / float(W)) * 2.0 - 1.0, -0.8, 0.8)
                        audio.play_grab(pan_g)
                elif 180.0 * spider.scale < dist < 290.0 * spider.scale and math.hypot(spider.vx, spider.vy) < 85.0:
                    crouch = 0.45

                max_spd = (250.0 + 460.0 * aggro) * speed_mult

            # Sub-stepped 120Hz IK physics for silky-smooth 60 FPS motion
            substeps = 2
            sub_dt = dt / substeps
            for _ in range(substeps):
                impacts = spider.update(
                    sub_dt,
                    target_pos=target,
                    cursor_pos=(mx, my),
                    max_speed=max_spd,
                    crouch=crouch,
                    aggro=aggro,
                    grab_amount=grab_amt,
                    force_heading=force_h,
                )
                for ix, iy, inten, leg_idx in impacts:
                    renderer.add_claw_scar(ix, iy, inten)
                    pan = clamp((ix / float(W)) * 2.0 - 1.0, -0.9, 0.9)
                    audio.play_step(now, pan, inten, leg_idx)

            if hijacking and use_overlay:
                cx = clamp(spider.x + math.cos(spider.heading) * 68.0 * spider.scale, 16.0, W - 16.0)
                cy = clamp(spider.y + math.sin(spider.heading) * 68.0 * spider.scale, 16.0, H - 16.0)
                set_global_cursor_pos(cx + desktop_x, cy + desktop_y)
                last_set_cursor = (cx, cy)
                mx, my = cx, cy

            renderer.update_trails(dt)

        # Render frame onto transparent chroma-key background (or dark OLED bg in windowed mode)
        screen.fill(CHROMA_KEY if use_overlay else (5, 5, 8))
        geom = spider.get_render_geometry()
        renderer.render(
            screen=screen,
            geom=geom,
            theme=THEMES[THEME_ORDER[theme_idx]],
            cursor_pos=(mx, my),
            grabbed=hijacking or (spider.grab_amount > 0.55),
            hud_msg=hud_msg,
            hud_alpha=clamp(hud_timer),
        )
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
