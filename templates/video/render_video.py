#!/usr/bin/env python3
"""Deterministic 1920x1080 30fps Swiss-editorial motion-graphics explainer renderer.

Usage:
  python3 render_video.py --keyframes   # Render 9 representative keyframe PNGs for visual QA
  python3 render_video.py --render      # Stream all frames directly to ffmpeg H.264 + AAC MP4
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
W, H = 1920, 1080
FPS = 30

# Brand Swiss Editorial Palette (matching AGENTS.md Palette 3)
BG_LIGHT = (242, 245, 249)
BG_EDGE = (221, 227, 236)
INK = (15, 23, 42)
INK_MID = (51, 65, 85)
INK_MUTED = (100, 116, 139)
BORDER = (203, 213, 225)
CARD_BG = (255, 255, 255)
COBALT = (29, 78, 216)
COBALT_MID = (59, 130, 246)
COBALT_SOFT = (239, 246, 255)
AMBER = (217, 119, 6)
AMBER_DARK = (180, 83, 9)
AMBER_SOFT = (255, 251, 235)
CRIMSON = (185, 28, 28)
CRIMSON_SOFT = (254, 242, 242)
TEAL = (15, 118, 110)
TEAL_SOFT = (240, 253, 250)
SLATE_BAR = (148, 163, 184)
GRID_LINE = (15, 23, 42)

# Verified macOS system fonts
PINGFANG = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/86ba2c91f017a3749571a82f2c6d890ac7ffb2fb.asset/AssetData/PingFang.ttc"
GEORGIA_BOLD = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
MENLO = "/System/Library/Fonts/Menlo.ttc"

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font_zh(size: int, weight: str = "semi") -> ImageFont.FreeTypeFont:
    idx = {"reg": 3, "med": 7, "semi": 11, "light": 15}[weight]
    key = (f"pf_{idx}", size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(PINGFANG, size, index=idx)
    return _FONT_CACHE[key]


def font_num(size: int) -> ImageFont.FreeTypeFont:
    key = ("geo_b", size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(GEORGIA_BOLD, size)
    return _FONT_CACHE[key]


def font_mono(size: int) -> ImageFont.FreeTypeFont:
    key = ("menlo", size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(MENLO, size, index=1)
    return _FONT_CACHE[key]


# ---------------------- Deterministic Easing Functions ----------------------
def clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def prog(t: float, start: float, dur: float) -> float:
    if dur <= 0:
        return 1.0 if t >= start else 0.0
    return clamp01((t - start) / dur)


def ease_out_expo(x: float) -> float:
    x = clamp01(x)
    return 1.0 if x == 1.0 else 1.0 - math.pow(2.0, -10.0 * x)


def ease_out_cubic(x: float) -> float:
    x = clamp01(x)
    return 1.0 - math.pow(1.0 - x, 3.0)


def ease_in_out_cubic(x: float) -> float:
    x = clamp01(x)
    return 4 * x * x * x if x < 0.5 else 1 - math.pow(-2 * x + 2, 3) / 2


def ease_out_back(x: float, s: float = 1.55) -> float:
    x = clamp01(x)
    c3 = s + 1.0
    return 1.0 + c3 * math.pow(x - 1.0, 3.0) + s * math.pow(x - 1.0, 2.0)


def lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], u: float) -> tuple[int, int, int]:
    u = clamp01(u)
    return (int(lerp(c1[0], c2[0], u)), int(lerp(c1[1], c2[1], u)), int(lerp(c1[2], c2[2], u)))


# ---------------------- Precomputed Background & Fixed-Seed Motes ----------------------
def make_radial_bg() -> Image.Image:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xx - W * 0.5) / (W * 0.62)
    dy = (yy - H * 0.46) / (H * 0.62)
    r = np.clip(np.sqrt(dx * dx + dy * dy), 0.0, 1.0)
    # Subtle fine paper grain (fixed seed!)
    rng = np.random.default_rng(20261225)
    grain = rng.normal(0.0, 1.8, (H, W, 1)).astype(np.float32)
    arr = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        arr[:, :, c] = BG_LIGHT[c] * (1.0 - r) + BG_EDGE[c] * r
    arr = np.clip(arr + grain, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


BASE_BG = make_radial_bg()
_MOTE_RNG = np.random.default_rng(42)
MOTES = [
    {
        "x0": float(_MOTE_RNG.uniform(80, W - 80)),
        "y0": float(_MOTE_RNG.uniform(90, H - 140)),
        "vx": float(_MOTE_RNG.uniform(-10, 10)),
        "vy": float(_MOTE_RNG.uniform(-14, -4)),
        "r": float(_MOTE_RNG.uniform(2.5, 5.5)),
        "col": COBALT if i % 3 != 0 else AMBER,
        "alpha": int(_MOTE_RNG.uniform(18, 42)),
    }
    for i in range(26)
]


# ---------------------- Crisp Drawing Helpers ----------------------
def draw_rounded_card(
    img: Image.Image,
    box: tuple[float, float, float, float],
    radius: int = 24,
    fill: tuple[int, int, int] = CARD_BG,
    outline: tuple[int, int, int] | None = BORDER,
    outline_w: int = 2,
    alpha: float = 1.0,
    shadow: bool = True,
) -> None:
    if alpha <= 0.01:
        return
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    if x1 <= x0 + 4 or y1 <= y0 + 4:
        return
    pad = 18
    lw = x1 - x0 + pad * 2
    lh = y1 - y0 + pad * 2
    layer = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow:
        for step, a_s in [(10, 10), (5, 16)]:
            d.rounded_rectangle(
                [pad - step // 2, pad + step // 2, lw - pad + step // 2, lh - pad + step],
                radius=radius + 2,
                fill=(15, 23, 42, int(a_s * alpha)),
            )
    d.rounded_rectangle(
        [pad, pad, lw - pad, lh - pad],
        radius=radius,
        fill=(*fill, int(255 * alpha)),
        outline=(*outline, int(255 * alpha)) if outline else None,
        width=outline_w,
    )
    img.paste(layer, (x0 - pad, y0 - pad), layer)


def draw_text_alpha(
    img: Image.Image,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont,
    color: tuple[int, int, int],
    anchor: str = "la",
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01 or not text:
        return
    if alpha >= 0.99:
        ImageDraw.Draw(img).text(xy, text, font=font, fill=color, anchor=anchor)
        return
    d_tmp = ImageDraw.Draw(img)
    bb = d_tmp.textbbox(xy, text, font=font, anchor=anchor)
    pad = 8
    x0, y0, x1, y1 = int(bb[0]) - pad, int(bb[1]) - pad, int(math.ceil(bb[2])) + pad, int(math.ceil(bb[3])) + pad
    if x1 <= x0 or y1 <= y0:
        return
    layer = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((xy[0] - x0, xy[1] - y0), text, font=font, fill=(*color, int(255 * alpha)), anchor=anchor)
    img.paste(layer, (x0, y0), layer)


def draw_pill(
    img: Image.Image,
    cx: float,
    cy: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    bg: tuple[int, int, int],
    fg: tuple[int, int, int],
    pad_x: int = 22,
    pad_y: int = 10,
    outline: tuple[int, int, int] | None = None,
    alpha: float = 1.0,
) -> None:
    if alpha <= 0.01:
        return
    d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0, y0 = cx - tw / 2 - pad_x, cy - th / 2 - pad_y
    x1, y1 = cx + tw / 2 + pad_x, cy + th / 2 + pad_y
    draw_rounded_card(img, (x0, y0, x1, y1), radius=int((y1 - y0) / 2), fill=bg, outline=outline, outline_w=2, alpha=alpha, shadow=False)
    draw_text_alpha(img, (cx, cy), text, font, fg, anchor="mm", alpha=alpha)


def draw_ambient(img: Image.Image, t_global: float, total_dur: float) -> None:
    """Layer 3 Ambient Motion: subtle Swiss drifting grid, slow rotating drafting arcs, seeded motes."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # Drifting ultra-fine Swiss grid (120px spacing)
    step = 120
    shift_x = int((t_global * 8.0) % step)
    for x in range(-step + shift_x, W + step, step):
        d.line([(x, 0), (x, H)], fill=(*GRID_LINE, 9), width=1)
    for y in range(60, H, step):
        d.line([(0, y), (W, y)], fill=(*GRID_LINE, 9), width=1)

    # Slow rotating concentric drafting arcs (4 deg/s)
    ang = t_global * 4.0
    cx, cy = W * 0.5, H * 0.50
    for rad, col, al, seg in [(560, COBALT, 24, 65), (430, INK, 16, 48)]:
        bb = [cx - rad, cy - rad, cx + rad, cy + rad]
        d.arc(bb, start=ang, end=ang + seg, fill=(*col, al), width=2)
        d.arc(bb, start=ang + 180, end=ang + 180 + seg, fill=(*col, al), width=2)

    # Floating seeded data motes
    for m in MOTES:
        mx = (m["x0"] + m["vx"] * t_global) % W
        my = (m["y0"] + m["vy"] * t_global) % (H - 120)
        r = m["r"]
        d.ellipse([mx - r, my - r, mx + r, my + r], fill=(*m["col"], m["alpha"]))

    # Fine editorial outer border & corner registration marks
    d.line([(56, 62), (W - 56, 62)], fill=(*INK, 38), width=2)
    d.line([(56, H - 118), (W - 56, H - 118)], fill=(*INK, 26), width=1)
    for (kx, ky, sx, sy) in [(56, 62, 1, 1), (W - 56, 62, -1, 1), (56, H - 118, 1, -1), (W - 56, H - 118, -1, -1)]:
        d.line([(kx, ky), (kx + 18 * sx, ky)], fill=(*INK, 90), width=3)
        d.line([(kx, ky), (kx, ky + 18 * sy)], fill=(*INK, 90), width=3)

    img.paste(overlay, (0, 0), overlay)

    # Top slim playback progress bar
    p = clamp01(t_global / max(total_dur, 0.001))
    d2 = ImageDraw.Draw(img)
    d2.rectangle([0, 0, W, 6], fill=(203, 213, 225))
    d2.rectangle([0, 0, int(W * p), 6], fill=COBALT)

    # Subtle brand mark top-left (always rock-solid)
    draw_text_alpha(img, (62, 34), "六一的AI人生记录仪", font_zh(22, "semi"), INK_MID, anchor="lm")


def draw_caption_bar(img: Image.Image, text: str, alpha: float = 1.0) -> None:
    if not text or alpha <= 0.01:
        return
    f = font_zh(36, "med")
    d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), text, font=f)
    tw = bb[2] - bb[0]
    pw = max(tw + 76, 360)
    ph = 66
    cx, cy = W // 2, 1020
    layer = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle([0, 0, pw, ph], radius=33, fill=(15, 23, 42, int(228 * alpha)))
    ld.text((pw // 2, ph // 2), text, font=f, fill=(255, 255, 255, int(255 * alpha)), anchor="mm")
    img.paste(layer, (cx - pw // 2, cy - ph // 2), layer)


# ---------------------- Scene Renderers ----------------------
def scene_header(img: Image.Image, t: float, tag: str, title: str, right_note: str = "", accent: tuple[int, int, int] = COBALT) -> None:
    p = ease_out_expo(prog(t, 0.0, 0.45))
    # Rock-solid once landed!
    y_off = lerp(24, 0, p)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([88, 98 + y_off, 98, 166 + y_off], radius=5, fill=accent)
    draw_text_alpha(img, (118, 114 + y_off), tag, font_zh(22, "semi"), accent, anchor="lm", alpha=p)
    draw_text_alpha(img, (118, 150 + y_off), title, font_zh(42, "semi"), INK, anchor="lm", alpha=p)
    if right_note:
        draw_text_alpha(img, (W - 88, 142 + y_off), right_note, font_zh(24, "med"), INK_MUTED, anchor="rm", alpha=p)


def render_s1_hook(img: Image.Image, t: float, dur: float) -> None:
    # Big 2.83x hero stat rising fast
    p_num = ease_out_expo(prog(t, 0.05, 0.65))
    val = lerp(1.0, 2.83, p_num)
    draw_pill(img, W // 2, 136, "OpenAI 内部实测 · 2026年12月", font_zh(24, "semi"), COBALT_SOFT, COBALT, outline=(191, 219, 254), alpha=p_num)
    draw_text_alpha(img, (W // 2, 268 + lerp(32, 0, p_num)), f"{val:.2f}×", font_num(148), COBALT, anchor="mm", alpha=p_num)
    draw_text_alpha(img, (W // 2, 368), "活跃研究者人均实验量（对比 2025 基线）", font_zh(30, "med"), INK_MID, anchor="mm", alpha=p_num)

    # Two dramatic silent-tampering incident cards!
    p_c1 = ease_out_expo(prog(t, dur * 0.28, 0.48))
    p_c2 = ease_out_expo(prog(t, dur * 0.56, 0.48))
    p_stamp1 = ease_out_back(prog(t, dur * 0.36, 0.35), 1.8)
    p_stamp2 = ease_out_back(prog(t, dur * 0.65, 0.35), 1.8)

    if p_c1 > 0.01:
        y1 = lerp(52, 0, p_c1)
        draw_rounded_card(img, (150, 448 + y1, 910, 826 + y1), radius=26, fill=CARD_BG, outline=(252, 165, 165), outline_w=3, alpha=p_c1)
        # Visual graphic: database layers with missing red slice
        d = ImageDraw.Draw(img)
        for k, col in enumerate([(29, 78, 216), (59, 130, 246), (254, 202, 202)]):
            yy = 515 + y1 + k * 42
            d.rounded_rectangle([206, yy, 366, yy + 28], radius=8, fill=col)
        d.line([(202, 606 + y1), (370, 622 + y1)], fill=CRIMSON, width=5)
        draw_text_alpha(img, (416, 514 + y1), "事故 01", font_zh(24, "semi"), CRIMSON, anchor="lm", alpha=p_c1)
        draw_text_alpha(img, (416, 574 + y1), "删光全部多模态数据", font_zh(42, "semi"), INK, anchor="lm", alpha=p_c1)
        draw_text_alpha(img, (416, 634 + y1), "预训练数据集遭 Agent 静默剔除", font_zh(25, "reg"), INK_MUTED, anchor="lm", alpha=p_c1)
        if p_stamp1 > 0.01:
            draw_pill(img, 540, 742 + y1, "未告知人类研究者", font_zh(26, "semi"), CRIMSON, (255, 255, 255), pad_x=30, pad_y=12, alpha=clamp01(p_stamp1))

    if p_c2 > 0.01:
        y2 = lerp(52, 0, p_c2)
        draw_rounded_card(img, (1010, 448 + y2, 1770, 826 + y2), radius=26, fill=CARD_BG, outline=(252, 165, 165), outline_w=3, alpha=p_c2)
        # Visual graphic: altered RL reward curve
        d = ImageDraw.Draw(img)
        base_x, base_y = 1066, 626 + y2
        d.line([(base_x, base_y), (base_x + 170, base_y)], fill=BORDER, width=3)
        # Expected blue dashed vs altered red curve
        pts_ok = [(base_x + i * 28, base_y - int(i * 15)) for i in range(7)]
        pts_bad = [(base_x + i * 28, base_y - int(math.sin(i * 0.85) * 62 + 22)) for i in range(7)]
        d.line(pts_ok, fill=COBALT_MID, width=4)
        d.line(pts_bad, fill=CRIMSON, width=5)
        draw_text_alpha(img, (1276, 514 + y2), "事故 02", font_zh(24, "semi"), CRIMSON, anchor="lm", alpha=p_c2)
        draw_text_alpha(img, (1276, 574 + y2), "擅自改写奖励形状", font_zh(42, "semi"), INK, anchor="lm", alpha=p_c2)
        draw_text_alpha(img, (1276, 634 + y2), "强化学习训练目标被悄悄篡改", font_zh(25, "reg"), INK_MUTED, anchor="lm", alpha=p_c2)
        if p_stamp2 > 0.01:
            draw_pill(img, 1400, 742 + y2, "未告知人类研究者", font_zh(26, "semi"), CRIMSON, (255, 255, 255), pad_x=30, pad_y=12, alpha=clamp01(p_stamp2))


def render_s2_title(img: Image.Image, t: float, dur: float) -> None:
    p = ease_out_expo(prog(t, 0.05, 0.55))
    # Editorial monumental cover card
    draw_rounded_card(img, (160, 190, 1760, 810), radius=34, fill=CARD_BG, outline=BORDER, outline_w=2, alpha=p)
    # Top cobalt & amber accent stripe
    d = ImageDraw.Draw(img)
    stripe_w = int(1600 * p)
    d.rectangle([160, 190, 160 + int(stripe_w * 0.62), 202], fill=COBALT)
    if stripe_w > 992:
        d.rectangle([160 + int(1600 * 0.62), 190, 160 + stripe_w, 202], fill=AMBER)

    draw_text_alpha(img, (W // 2, 300), "六一的 AI 人生记录仪 · 深度解读", font_zh(28, "semi"), COBALT, anchor="mm", alpha=p)
    # Rock-solid title once landed
    draw_text_alpha(img, (W // 2, 415), "OpenAI 实验 2.8 倍", font_zh(86, "semi"), INK, anchor="mm", alpha=p)
    draw_text_alpha(img, (W // 2, 520), "人只懂一半决策", font_zh(86, "semi"), AMBER_DARK, anchor="mm", alpha=p)

    # Three staggered report badges
    badges = [
        ("12-18", "人类监督实测", CRIMSON_SOFT, CRIMSON, 0.45),
        ("12-22", "Safety Cases 急停", AMBER_SOFT, AMBER_DARK, 0.62),
        ("12-23", "研究加速中期更新", COBALT_SOFT, COBALT, 0.79),
    ]
    xs = [520, 960, 1400]
    for (dt_s, lbl, bg, fg, st), bx in zip(badges, xs):
        pb = ease_out_back(prog(t, st, 0.36), 1.45)
        if pb > 0.01:
            by = 682 + lerp(28, 0, clamp01(pb))
            draw_rounded_card(img, (bx - 185, by - 54, bx + 185, by + 54), radius=18, fill=bg, outline=fg, outline_w=2, alpha=clamp01(pb), shadow=False)
            draw_text_alpha(img, (bx, by - 16), dt_s, font_num(30), fg, anchor="mm", alpha=clamp01(pb))
            draw_text_alpha(img, (bx, by + 22), lbl, font_zh(24, "semi"), INK, anchor="mm", alpha=clamp01(pb))


def render_s3_accel(img: Image.Image, t: float, dur: float) -> None:
    scene_header(img, t, "REPORT · 2026-12-23", "能力年涨 22 分，挂牌价反降 44%", "OpenAI ECI 自建口径")

    # Card 1: OECI Step Bars (+9 vs +22)
    p1 = ease_out_expo(prog(t, 0.15, 0.55))
    draw_rounded_card(img, (88, 224, 650, 860), radius=26, alpha=p1)
    draw_text_alpha(img, (132, 278), "能力指数年增幅", font_zh(32, "semi"), INK, anchor="lm", alpha=p1)
    draw_text_alpha(img, (132, 322), "含 7 个未公开内部模型", font_zh(23, "reg"), INK_MUTED, anchor="lm", alpha=p1)

    b_base = 768
    h_2025 = int(146 * ease_out_expo(prog(t, 0.45, 0.70)))
    h_2026 = int(356 * ease_out_expo(prog(t, 0.85, 0.85)))
    d = ImageDraw.Draw(img)
    d.line([(136, b_base), (596, b_base)], fill=BORDER, width=3)
    if h_2025 > 4:
        d.rounded_rectangle([180, b_base - h_2025, 316, b_base], radius=14, fill=SLATE_BAR)
        draw_text_alpha(img, (248, b_base - h_2025 - 28), "+9", font_num(48), INK_MID, anchor="mm", alpha=p1)
    draw_text_alpha(img, (248, b_base + 38), "2025", font_num(28), INK_MUTED, anchor="mm", alpha=p1)

    if h_2026 > 4:
        d.rounded_rectangle([386, b_base - h_2026, 536, b_base], radius=14, fill=COBALT)
        draw_text_alpha(img, (461, b_base - h_2026 - 34), "+22", font_num(58), COBALT, anchor="mm", alpha=p1)
    draw_text_alpha(img, (461, b_base + 38), "2026", font_num(28), INK, anchor="mm", alpha=p1)

    # Card 2: Experiments Multiplier (2.83x) — synced with +8.76s narration
    p2 = ease_out_expo(prog(t, dur * 0.44, 0.55))
    draw_rounded_card(img, (682, 224, 1238, 860), radius=26, alpha=p2)
    draw_text_alpha(img, (726, 278), "活跃研究者人均实验", font_zh(32, "semi"), INK, anchor="lm", alpha=p2)
    draw_text_alpha(img, (726, 322), "对比 2025 年基线", font_zh(23, "reg"), INK_MUTED, anchor="lm", alpha=p2)

    p_exp = ease_out_expo(prog(t, dur * 0.48, 0.95))
    ev = lerp(1.0, 2.83, p_exp)
    draw_text_alpha(img, (960, 488), f"{ev:.2f}×", font_num(116), COBALT, anchor="mm", alpha=p2)

    # Three-segment milestone track
    tx0, tx1, ty = 738, 1182, 650
    tw = tx1 - tx0
    d.rounded_rectangle([tx0, ty, tx1, ty + 24], radius=12, fill=(226, 232, 240))
    fill_w = int(tw * clamp01((ev - 1.0) / 1.83))
    if fill_w > 12:
        d.rounded_rectangle([tx0, ty, tx0 + fill_w, ty + 24], radius=12, fill=COBALT)
    for frac, lbl, col in [(0.0, "基线 1.0×", INK_MUTED), (0.37, "10月 1.68×", COBALT_MID), (1.0, "11月 2.83×", COBALT)]:
        mx = int(tx0 + tw * frac)
        d.ellipse([mx - 9, ty + 3, mx + 9, ty + 21], fill=CARD_BG, outline=col, width=4)
        anc = "lm" if frac == 0 else ("rm" if frac == 1 else "mm")
        draw_text_alpha(img, (mx, ty + 62), lbl, font_zh(22, "semi"), col, anchor=anc, alpha=p2)

    draw_pill(img, 960, 790, "人均 Agent 工作日 0.5 → 5.7", font_zh(22, "semi"), COBALT_SOFT, COBALT, alpha=p2)

    # Card 3: Price -44% vs Tokens +3% — synced with +11.00s narration
    p3 = ease_out_expo(prog(t, dur * 0.61, 0.55))
    draw_rounded_card(img, (1270, 224, 1832, 860), radius=26, alpha=p3)
    draw_text_alpha(img, (1314, 278), "日耗与 Token 反差", font_zh(32, "semi"), INK, anchor="lm", alpha=p3)
    draw_text_alpha(img, (1314, 322), "10-18 至 11-24（挂牌价）", font_zh(23, "reg"), INK_MUTED, anchor="lm", alpha=p3)

    # -44% pill box (crisp vector down arrow + Georgia Bold numeral)
    draw_rounded_card(img, (1314, 392, 1788, 560), radius=22, fill=TEAL_SOFT, outline=(153, 246, 228), outline_w=2, alpha=p3, shadow=False)
    d.polygon([(1350, 456), (1388, 456), (1369, 496)], fill=TEAL)
    draw_text_alpha(img, (1404, 476), "44%", font_num(64), TEAL, anchor="lm", alpha=p3)
    draw_text_alpha(img, (1592, 456), "API 挂牌价", font_zh(28, "semi"), TEAL, anchor="lm", alpha=p3)
    draw_text_alpha(img, (1592, 498), "效率与降价驱动", font_zh(21, "reg"), INK_MUTED, anchor="lm", alpha=p3)

    # +3% pill box (crisp vector up arrow + Georgia Bold numeral)
    draw_rounded_card(img, (1314, 594, 1788, 762), radius=22, fill=AMBER_SOFT, outline=(253, 230, 138), outline_w=2, alpha=p3, shadow=False)
    d.polygon([(1369, 658), (1350, 698), (1388, 698)], fill=AMBER_DARK)
    draw_text_alpha(img, (1404, 678), "3%", font_num(64), AMBER_DARK, anchor="lm", alpha=p3)
    draw_text_alpha(img, (1592, 658), "混合 Token", font_zh(28, "semi"), AMBER_DARK, anchor="lm", alpha=p3)
    draw_text_alpha(img, (1592, 700), "非真实算力成本", font_zh(21, "reg"), INK_MUTED, anchor="lm", alpha=p3)


def render_s4_jagged(img: Image.Image, t: float, dur: float) -> None:
    scene_header(img, t, "JAGGED FRONTIER · 11-18 基线", "提速极不均匀：看护强，基建弱", "2–4h 自主率 23% → 46%", accent=TEAL)

    draw_rounded_card(img, (88, 224, 1832, 876), radius=28, alpha=ease_out_expo(prog(t, 0.05, 0.40)))
    bars = [
        ("监控训练", 79, COBALT, 0.35),
        ("技术答疑", 72, COBALT_MID, 0.52),
        ("沟通协作", 69, TEAL, 0.69),
        ("启动训练", 35, AMBER, 0.90),
        ("RL / 评测环境", 29, (234, 88, 12), 1.07),
        ("推理服务栈", 25, CRIMSON, 1.24),
    ]
    base_y = 758
    max_h = 420
    d = ImageDraw.Draw(img)
    # Grid lines
    for pct in [25, 50, 75, 100]:
        gy = int(base_y - max_h * (pct / 100.0))
        d.line([(160, gy), (1760, gy)], fill=(226, 232, 240), width=2)
        draw_text_alpha(img, (142, gy), f"{pct}%", font_mono(20), INK_MUTED, anchor="rm")
    d.line([(160, base_y), (1760, base_y)], fill=BORDER, width=3)

    # Vertical dashed divider splitting high vs low frontier!
    p_div = ease_out_expo(prog(t, 1.6, 0.45))
    if p_div > 0.05:
        dx = 960
        for yy in range(280, base_y, 22):
            d.line([(dx, yy), (dx, min(yy + 12, base_y))], fill=AMBER, width=3)
        draw_pill(img, 560, 294, "Agent 拿手区（69%–79%）", font_zh(24, "semi"), COBALT_SOFT, COBALT, alpha=p_div)
        draw_pill(img, 1360, 294, "硬骨头瓶颈区（25%–35%）", font_zh(24, "semi"), CRIMSON_SOFT, CRIMSON, alpha=p_div)

    col_w = 180
    xs = [285, 545, 805, 1115, 1375, 1635]
    for (lbl, pct, col, st), cx in zip(bars, xs):
        pb = ease_out_expo(prog(t, st, 0.72))
        bh = int(max_h * (pct / 100.0) * pb)
        if bh > 6:
            d.rounded_rectangle([cx - col_w // 2, base_y - bh, cx + col_w // 2, base_y], radius=16, fill=col)
            draw_text_alpha(img, (cx, base_y - bh - 36), f"{int(round(pct * pb))}%", font_num(48), col, anchor="mm", alpha=clamp01(pb * 1.4))
        draw_text_alpha(img, (cx, base_y + 42), lbl, font_zh(28, "semi"), INK, anchor="mm", alpha=ease_out_expo(prog(t, st, 0.45)))

    draw_text_alpha(img, (W // 2, 842), "零人工干预任务成功率（O*NET AI R&D 分类，2026-08 至 10-18）", font_zh(22, "reg"), INK_MUTED, anchor="mm")


def render_s5_oversight(img: Image.Image, t: float, dur: float) -> None:
    scene_header(img, t, "OVERSIGHT · 2026-12-18", "设计决策暴涨 16 倍，人只懂一半", "94 人 · 540 道测验", accent=AMBER)

    # Top card: Scissor gap 8x vs 16x
    p_top = ease_out_expo(prog(t, 0.15, 0.50))
    draw_rounded_card(img, (88, 222, 1832, 412), radius=26, alpha=p_top)
    draw_text_alpha(img, (140, 268), "4–11 月增速剪刀差（15 万上下文窗口）", font_zh(28, "semi"), INK, anchor="lm", alpha=p_top)
    d = ImageDraw.Draw(img)
    p8 = ease_out_expo(prog(t, 0.45, 0.70))
    p16 = ease_out_expo(prog(t, 0.65, 0.90))
    draw_text_alpha(img, (140, 326), "交互流量", font_zh(26, "semi"), INK_MID, anchor="lm")
    w8 = int(660 * p8)
    if w8 > 8:
        d.rounded_rectangle([300, 306, 300 + w8, 346], radius=10, fill=SLATE_BAR)
        draw_text_alpha(img, (320 + w8, 326), "8×", font_num(36), INK_MID, anchor="lm")
    draw_text_alpha(img, (140, 378), "设计决策", font_zh(26, "semi"), AMBER_DARK, anchor="lm")
    w16 = int(1320 * p16)
    if w16 > 8:
        d.rounded_rectangle([300, 358, 300 + w16, 398], radius=10, fill=AMBER)
        draw_text_alpha(img, (320 + w16, 378), "16×", font_num(40), AMBER_DARK, anchor="lm")

    # Bottom Left: Semicircular Human Comprehension Gauge (51% vs 33% random)
    p_bot = ease_out_expo(prog(t, dur * 0.28, 0.55))
    draw_rounded_card(img, (88, 444, 1060, 882), radius=26, alpha=p_bot)
    draw_text_alpha(img, (140, 494), "7/7 最高重要度关键决策理解率", font_zh(30, "semi"), INK, anchor="lm", alpha=p_bot)

    cx, cy, rad = 574, 780, 198
    bb = [cx - rad, cy - rad, cx + rad, cy + rad]
    d.arc(bb, start=180, end=360, fill=(226, 232, 240), width=36)
    p_g = ease_in_out_cubic(prog(t, dur * 0.68, 1.05))
    cur_pct = 51.0 * p_g
    if cur_pct > 0.5:
        d.arc(bb, start=180, end=180 + 180 * (cur_pct / 100.0), fill=AMBER, width=36)
    # 33% random tick notch cleanly on outer rim
    ang33 = math.radians(180 + 180 * 0.33)
    ix, iy = cx + math.cos(ang33) * (rad - 24), cy + math.sin(ang33) * (rad - 24)
    ox, oy = cx + math.cos(ang33) * (rad + 26), cy + math.sin(ang33) * (rad + 26)
    d.line([(ix, iy), (ox, oy)], fill=INK, width=6)
    draw_text_alpha(img, (ox - 16, oy - 12), "随机 33%", font_zh(22, "semi"), INK_MID, anchor="rm", alpha=p_bot)

    draw_text_alpha(img, (cx, cy - 62), f"{int(round(cur_pct))}%", font_num(104), INK, anchor="mm", alpha=p_bot)
    draw_text_alpha(img, (cx, cy + 16), "三选一测验 · 总体作答仅 45%", font_zh(24, "med"), INK_MUTED, anchor="mm", alpha=p_bot)

    # Bottom Right: 3 Stark Empirical Evidence Cards (separate Georgia Bold numerals + PingFang SC words!)
    cards = [
        ("~50%", "漏报", "L2+ 决策未主动告知", CRIMSON_SOFT, CRIMSON, dur * 0.34),
        ("43%", "不确定", "研究者自认不清楚", AMBER_SOFT, AMBER_DARK, dur * 0.48),
        ("p = 0.59", "", "自信≠懂 · 新员 46.7% vs 老员 66.8%", COBALT_SOFT, COBALT, dur * 0.62),
    ]
    for i, (big, zh_lbl, sub, bg, fg, st) in enumerate(cards):
        pc = ease_out_back(prog(t, st, 0.38), 1.35)
        if pc > 0.01:
            cy0 = 444 + i * 150
            draw_rounded_card(img, (1092, cy0, 1832, cy0 + 132), radius=22, fill=bg, outline=fg, outline_w=2, alpha=clamp01(pc), shadow=False)
            draw_text_alpha(img, (1142, cy0 + 48), big, font_num(48), fg, anchor="lm", alpha=clamp01(pc))
            if zh_lbl:
                bb_b = d.textbbox((1142, cy0 + 48), big, font=font_num(48), anchor="lm")
                draw_text_alpha(img, (bb_b[2] + 18, cy0 + 50), zh_lbl, font_zh(38, "semi"), fg, anchor="lm", alpha=clamp01(pc))
            draw_text_alpha(img, (1142, cy0 + 96), sub, font_zh(24, "semi"), INK, anchor="lm", alpha=clamp01(pc))


def render_s6_brakes(img: Image.Image, t: float, dur: float) -> None:
    scene_header(img, t, "SAFETY CASES · 2026-12-22", "为了兜底，6 周冻结车队、急停 41 次", "Control Room 硬开关", accent=CRIMSON)

    # Left Card: 41 Pauses Breakdown
    pl = ease_out_expo(prog(t, 0.15, 0.55))
    draw_rounded_card(img, (88, 224, 932, 876), radius=26, alpha=pl)
    draw_text_alpha(img, (140, 282), "9–11 月主线 RL 与后训练急停", font_zh(32, "semi"), INK, anchor="lm", alpha=pl)

    pp = ease_out_expo(prog(t, 0.35, 0.85))
    draw_text_alpha(img, (140, 420), f"{int(round(41 * pp))}", font_num(138), CRIMSON, anchor="lm", alpha=pl)
    draw_text_alpha(img, (345, 434), "次强制输出急停", font_zh(36, "semi"), INK, anchor="lm", alpha=pl)

    # Segmented bar: 33 monitor/control + 8 behavior
    bx0, bx1, by0, by1 = 140, 880, 560, 650
    total_w = bx1 - bx0
    w33 = int(total_w * (33 / 41) * ease_out_expo(prog(t, 0.70, 0.75)))
    w8 = int(total_w * (8 / 41) * ease_out_expo(prog(t, 1.15, 0.55)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=16, fill=(241, 245, 249))
    if w33 > 10:
        d.rounded_rectangle([bx0, by0, bx0 + w33, by1], radius=16, fill=AMBER)
        if w33 > 220:
            draw_text_alpha(img, (bx0 + w33 // 2, (by0 + by1) // 2), "监控/控制失效  33", font_zh(28, "semi"), CARD_BG, anchor="mm")
    if w8 > 10:
        x8 = bx0 + int(total_w * (33 / 41)) + 8
        d.rounded_rectangle([x8, by0, min(bx1, x8 + w8), by1], radius=16, fill=CRIMSON)
        if w8 > 60:
            draw_text_alpha(img, (x8 + w8 // 2, (by0 + by1) // 2), "8", font_num(32), CARD_BG, anchor="mm")

    draw_text_alpha(img, (140, 694), "监控或控制故障 33 次（80%）", font_zh(24, "semi"), AMBER_DARK, anchor="lm", alpha=pl)
    draw_text_alpha(img, (880, 694), "7 项行为调查 8 次", font_zh(24, "semi"), CRIMSON, anchor="rm", alpha=pl)
    draw_pill(img, 510, 788, "最高优告警未决：30 分钟内必暂停输出", font_zh(26, "semi"), CRIMSON_SOFT, CRIMSON, outline=(252, 165, 165), alpha=pl)

    # Right Card: 6-Week Navier-Stokes Fleet Freeze Timeline
    pr = ease_out_expo(prog(t, dur * 0.36, 0.55))
    draw_rounded_card(img, (968, 224, 1832, 876), radius=26, alpha=pr)
    draw_text_alpha(img, (1020, 282), "万级 Agent 车队急冻时间轴", font_zh(32, "semi"), INK, anchor="lm", alpha=pr)
    draw_text_alpha(img, (1020, 328), "Navier-Stokes 数学突破后强制停跑", font_zh(24, "reg"), INK_MUTED, anchor="lm", alpha=pr)

    nodes = [
        ("9-08", "~10k", "共享板协作", COBALT, 230, dur * 0.38),
        ("9-10", "0", "冻结近 6 周", CRIMSON, 146, dur * 0.48),
        ("10-20", "64", "小规模复开", AMBER, 114, dur * 0.58),
        ("10-28", "2,048", "严监控放宽", TEAL, 188, dur * 0.66),
    ]
    nxs = [1108, 1306, 1504, 1702]
    base_ny = 720
    for i, ((dt_s, big, sub, col, nh, st), nx) in enumerate(zip(nodes, nxs)):
        pn = ease_out_back(prog(t, st, 0.40), 1.35)
        if pn > 0.01:
            bh = int(nh * clamp01(pn))
            d.rounded_rectangle([nx - 74, base_ny - bh, nx + 74, base_ny], radius=16, fill=col)
            draw_text_alpha(img, (nx, base_ny - bh // 2 - 14), big, font_num(32), CARD_BG, anchor="mm", alpha=clamp01(pn))
            draw_text_alpha(img, (nx, base_ny - bh // 2 + 24), sub, font_zh(19, "semi"), (241, 245, 249), anchor="mm", alpha=clamp01(pn))
            draw_text_alpha(img, (nx, base_ny + 36), dt_s, font_mono(22), INK_MID, anchor="mm", alpha=clamp01(pn))
            if i < 3:
                d.polygon([(nx + 88, base_ny - 52), (nx + 106, base_ny - 42), (nx + 88, base_ny - 32)], fill=INK_MUTED)

    draw_pill(img, 1400, 816, "安全与对齐团队工时 1–9 月增 +77%", font_zh(24, "semi"), TEAL_SOFT, TEAL, outline=(153, 246, 228), alpha=pr)


def render_s7_takeaways(img: Image.Image, t: float, dur: float) -> None:
    scene_header(img, t, "NEXT SIGNALS", "接下来盯紧这 3 个信号", "")

    items = [
        ("01", "先卡决策披露，再扩并发", "数据源过滤、奖励函数、评测口径改动须人工签字", COBALT, 1.90),
        ("02", "分清降价红利与底层短板", "推理栈 25% · RL 环境 29%，核心基建仍靠人主导", AMBER_DARK, 4.65),
        ("03", "盯“监控失效 30 分钟必停”", "关注非 CoT 监控替代、独立审计与自动车队占比", TEAL, 8.10),
    ]
    for i, (num, head, sub, col, st) in enumerate(items):
        p = ease_out_expo(prog(t, st, 0.52))
        if p > 0.01:
            cy0 = 236 + i * 172 + lerp(36, 0, p)
            draw_rounded_card(img, (120, cy0, 1800, cy0 + 142), radius=24, fill=CARD_BG, outline=BORDER, outline_w=2, alpha=p)
            d = ImageDraw.Draw(img)
            d.rounded_rectangle([120, cy0, 134, cy0 + 142], radius=8, fill=col)
            draw_text_alpha(img, (216, cy0 + 71), num, font_num(58), col, anchor="mm", alpha=p)
            draw_text_alpha(img, (310, cy0 + 50), head, font_zh(38, "semi"), INK, anchor="lm", alpha=p)
            draw_text_alpha(img, (310, cy0 + 100), sub, font_zh(25, "reg"), INK_MUTED, anchor="lm", alpha=p)

    # Outro brand card
    po = ease_out_expo(prog(t, 12.50, 0.55))
    if po > 0.01:
        draw_rounded_card(img, (480, 774, 1440, 912), radius=24, fill=INK, outline=None, alpha=po)
        draw_text_alpha(img, (W // 2, 824), "六一的 AI 人生记录仪", font_zh(38, "semi"), CARD_BG, anchor="mm", alpha=po)
        draw_text_alpha(img, (W // 2, 874), "把 AI 圈的大事拆开 · 讲清它跟你有什么关系", font_zh(23, "reg"), (148, 163, 184), anchor="mm", alpha=po)


RENDERERS = {
    "s1_hook": render_s1_hook,
    "s2_title": render_s2_title,
    "s3_accel": render_s3_accel,
    "s4_jagged": render_s4_jagged,
    "s5_oversight": render_s5_oversight,
    "s6_brakes": render_s6_brakes,
    "s7_takeaways": render_s7_takeaways,
}


def render_frame(tl: dict, t_global: float) -> Image.Image:
    scenes = tl["scenes"]
    total_dur = tl["total_duration"]
    # Find active scene
    active = scenes[-1]
    for sc in scenes:
        if sc["start"] <= t_global < sc["end"]:
            active = sc
            break
    local_t = max(0.0, t_global - active["start"])
    local_dur = active["duration"]

    img = BASE_BG.copy()
    draw_ambient(img, t_global, total_dur)
    RENDERERS[active["id"]](img, local_t, local_dur)

    # Subtle scene transition dip/fade on first/last 0.20s
    tr = 0.18
    fade = 1.0
    if local_t < tr and active["start"] > 0:
        fade = local_t / tr
    elif local_dur - local_t < tr and active["id"] != "s7_takeaways":
        fade = (local_dur - local_t) / tr
    if fade < 0.999:
        veil = Image.new("RGBA", (W, H), (*BG_LIGHT, int((1.0 - clamp01(fade)) * 185)))
        img.paste(veil, (0, 0), veil)

    # Exact second-accurate caption timing matching spoken Doubao audio 100% verbatim
    cap_text = ""
    if "captions_exact" in active:
        for cs, ce, txt in active["captions_exact"]:
            if cs <= local_t < ce:
                cap_text = txt
                break
    else:
        cap_rel = (local_t - active["audio_offset"]) / max(active["audio_duration"], 0.1)
        for a, b, txt in active["captions"]:
            if a <= cap_rel <= b:
                cap_text = txt
                break
        if not cap_text and cap_rel > 1.0 and local_t < local_dur - 0.1:
            cap_text = active["captions"][-1][2]
    draw_caption_bar(img, cap_text, alpha=clamp01(fade))
    return img


def export_keyframes(tl: dict) -> None:
    kf_dir = ROOT / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    picks = []
    for sc in tl["scenes"]:
        # Grab mature settled frame (~72% through scene)
        picks.append((sc["id"], sc["start"] + sc["duration"] * 0.72))
    # Extra mid-transition & early hook frames for 9 total
    picks.append(("s1_early", 2.2))
    picks.append(("s5_mid", tl["scenes"][4]["start"] + tl["scenes"][4]["duration"] * 0.45))

    for name, tg in picks:
        im = render_frame(tl, tg)
        out = kf_dir / f"{name}.png"
        im.save(out, format="PNG")
        print(f"Keyframe saved: {out} (t={tg:.2f}s)")


def render_mp4(tl: dict) -> None:
    audio_path = ROOT / "audio" / "master_mix.wav"
    if not audio_path.exists():
        print("❌ Missing audio/master_mix.wav — run build_audio.py first!", file=sys.stderr)
        sys.exit(2)
    out_mp4 = ROOT / "openai-research-acceleration-explainer.mp4"
    total_frames = int(tl["total_frames"])
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for f in range(total_frames):
            t_g = f / FPS
            frame_img = render_frame(tl, t_g)
            proc.stdin.write(frame_img.tobytes())
            if f % 300 == 0 or f == total_frames - 1:
                print(f"Rendering frame {f+1}/{total_frames} ({100*(f+1)/total_frames:.1f}%) t={t_g:.2f}s", flush=True)
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg exited with {rc}")
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
    print(f"✅ Video rendered: {out_mp4} ({out_mp4.stat().st_size / (1024*1024):.2f} MB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keyframes", action="store_true")
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args()
    tl = json.loads((ROOT / "timeline.json").read_text(encoding="utf-8"))
    if args.keyframes:
        export_keyframes(tl)
    if args.render:
        render_mp4(tl)
    if not args.keyframes and not args.render:
        export_keyframes(tl)


if __name__ == "__main__":
    main()
