#!/usr/bin/env python3
"""
crt-profile — generate a CRT-terminal-style animated profile GIF for your GitHub README.

Usage:
    python build.py path/to/profile.yaml
"""

import math
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps


# ---------- card layout ---------------------------------------------------

def build_card(title: str, fields: list[list[str]]) -> list[str]:
    """Auto-format the kerwin@github-style box from field pairs.

    `fields` is a list of [label, value]. An empty label produces a
    continuation row (value aligned under the values column, no label).
    """
    max_label = max(
        (len(label) + 1 for label, _ in fields if label),  # +1 for colon
        default=0,
    )
    max_value = max((len(value) for _, value in fields), default=0)

    inner_w = 2 + max_label + 2 + max_value + 2
    title_str = f" {title} "
    if len(title_str) + 2 > inner_w:
        inner_w = len(title_str) + 2

    lines: list[str] = []

    pad = inner_w - 1 - len(title_str)
    lines.append("┌─" + title_str + "─" * pad + "┐")
    lines.append("│" + " " * inner_w + "│")

    for label, value in fields:
        if label:
            label_str = f"{label}:".ljust(max_label)
            content = "  " + label_str + "  " + value
        else:
            content = "  " + " " * max_label + "  " + value
        lines.append("│" + content.ljust(inner_w) + "│")

    lines.append("│" + " " * inner_w + "│")
    lines.append("└" + "─" * inner_w + "┘")
    return lines


# ---------- pixel-dot portrait --------------------------------------------

def build_pixel_portrait(src_path: str, grid_w: int, cell_size: int,
                         invert: bool, shape: str) -> Image.Image:
    img = Image.open(src_path).convert("L")
    if invert:
        img = ImageOps.invert(img)
    img = ImageOps.autocontrast(img, cutoff=2)
    aspect = img.height / img.width
    grid_h = int(grid_w * aspect)
    img = img.resize((grid_w, grid_h), Image.LANCZOS)
    px = list(img.getdata())

    canvas = Image.new("RGBA", (grid_w * cell_size, grid_h * cell_size), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    r = max(1, cell_size // 2 - 1)
    for y in range(grid_h):
        for x in range(grid_w):
            v = px[y * grid_w + x]
            if v < 8:
                continue
            color = (int(v * 0.20), int(v * 0.95), int(v * 0.45), 255)
            x0 = x * cell_size
            y0 = y * cell_size
            if shape == "dots":
                cx = x0 + cell_size // 2
                cy = y0 + cell_size // 2
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
            else:  # squares
                d.rectangle([x0, y0, x0 + cell_size - 1, y0 + cell_size - 1], fill=color)
    return canvas


# ---------- frame composition ---------------------------------------------

def make_paint_overlay(line_y: int, width: int, height: int,
                       fill_intensity: int, peak_intensity: int,
                       sigma: float) -> Image.Image:
    """Soft scan band centered at line_y, with a persistent fill above (its trail).

    sigma == 0 produces a hard 1px line.
    """
    overlay = Image.new("RGB", (width, height), (0, 0, 0))
    d = ImageDraw.Draw(overlay)

    if sigma <= 0:
        if line_y > 0:
            d.rectangle([0, 0, width, line_y],
                        fill=(0, fill_intensity, fill_intensity // 3))
        if 0 <= line_y < height:
            d.line([(0, line_y), (width, line_y)],
                   fill=(0, peak_intensity * 2, peak_intensity * 2 // 3))
        return overlay

    two_sigma_sq = 2 * sigma * sigma
    for y in range(height):
        dist = y - line_y
        gauss = peak_intensity * math.exp(-(dist * dist) / two_sigma_sq)
        v = int(fill_intensity + gauss) if y <= line_y else int(gauss)
        if v > 0:
            d.line([(0, y), (width, y)],
                   fill=(0, min(v, 255), min(v, 255) // 3))
    return overlay


def add_scanlines(img: Image.Image) -> Image.Image:
    overlay = Image.new("RGB", img.size, (0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for y in range(0, img.height, 2):
        d.line([(0, y), (img.width, y)], fill=(0, 0, 0), width=1)
    return Image.blend(img, overlay, 0.18)


def add_glow(img: Image.Image) -> Image.Image:
    blur = img.filter(ImageFilter.GaussianBlur(radius=1.5))
    return Image.blend(img, blur, 0.35)


# ---------- main ----------------------------------------------------------

def render(config: dict, base_dir: Path) -> None:
    avatar_path = (base_dir / config["avatar"]).resolve()
    output_path = (base_dir / config["output"]).resolve()

    portrait_cfg = config.get("portrait", {})
    portrait = build_pixel_portrait(
        str(avatar_path),
        grid_w=portrait_cfg.get("grid_w", 80),
        cell_size=portrait_cfg.get("cell_size", 6),
        invert=portrait_cfg.get("invert", True),
        shape=portrait_cfg.get("shape", "dots"),
    )

    card_lines = build_card(
        config["card"]["title"],
        config["card"]["fields"],
    )

    font_cfg = config.get("font", {})
    font_path = font_cfg.get("path", "/System/Library/Fonts/Menlo.ttc")
    font_size = font_cfg.get("size", 14)
    line_h = font_cfg.get("line_height", 16)
    char_w = font_cfg.get("char_width", 8)
    font = ImageFont.truetype(font_path, font_size)

    colors = config.get("colors", {})
    bg = tuple(colors.get("background", [5, 15, 8]))
    bright = tuple(colors.get("green_bright", [140, 255, 140]))

    portrait_x = 30
    portrait_y = 30
    card_x = portrait_x + portrait.width + 30
    card_y = portrait_y + 60

    prompt_text = config.get("prompt", "user@host:~$ ")
    prompt_y = portrait_y + portrait.height + 20
    canvas_w = card_x + len(card_lines[0]) * char_w + 40
    canvas_h = prompt_y + 30

    def base_frame() -> Image.Image:
        img = Image.new("RGB", (canvas_w, canvas_h), bg)
        img.paste(portrait, (portrait_x, portrait_y), portrait)
        d = ImageDraw.Draw(img)
        for i, line in enumerate(card_lines):
            d.text((card_x, card_y + i * line_h), line, font=font, fill=bright)
        return img

    anim = config.get("animation", {})
    scan_seconds = anim.get("scan_seconds", 4.0)
    hold_seconds = anim.get("hold_seconds", 1.5)
    scan_dur = anim.get("scan_dur_ms", 100)
    hold_dur = anim.get("hold_dur_ms", 500)
    sigma = anim.get("band_sigma", 2.8)
    fill_intensity = anim.get("fill_intensity", 12)
    peak_intensity = anim.get("peak_intensity", 30)
    uniform_stutter = anim.get("uniform_stutter", True)

    n_scan = max(1, int(round(scan_seconds * 1000 / scan_dur)))
    n_hold = max(1, int(round(hold_seconds * 1000 / hold_dur)))

    if uniform_stutter:
        n_ticks = max(1, n_scan // 2)
        step = 1.0 / n_ticks
        positions: list[float] = []
        y_norm = 0.0
        for i in range(n_scan):
            if i % 2 == 1:
                y_norm = min(1.0, y_norm + step)
            positions.append(y_norm)
    else:
        positions = [(i + 1) / n_scan for i in range(n_scan)]
    positions[-1] = 1.0

    def render_frame(line_y: int, cursor_on: bool) -> Image.Image:
        img = base_frame()
        img = add_glow(img)
        img = add_scanlines(img)
        overlay = make_paint_overlay(line_y, img.width, img.height,
                                     fill_intensity, peak_intensity, sigma)
        img = ImageChops.add(img, overlay)
        d = ImageDraw.Draw(img)
        d.text((portrait_x, prompt_y), prompt_text, font=font, fill=bright)
        if cursor_on:
            cx = portrait_x + len(prompt_text) * char_w
            d.rectangle([cx, prompt_y + 2, cx + char_w - 1, prompt_y + line_h - 2],
                        fill=bright)
        return img

    frames: list[Image.Image] = []
    durations: list[int] = []
    for i, p in enumerate(positions):
        frames.append(render_frame(int(p * canvas_h), (i // 5) % 2 == 0))
        durations.append(scan_dur)
    for i in range(n_hold):
        frames.append(render_frame(canvas_h, i % 2 == 0))
        durations.append(hold_dur)

    quantized = [f.quantize(colors=64, method=Image.MEDIANCUT) for f in frames]
    quantized[0].save(
        output_path,
        save_all=True,
        append_images=quantized[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=2,
    )

    size_kb = output_path.stat().st_size / 1024
    print(f"Wrote {output_path} ({canvas_w}x{canvas_h}, {len(frames)} frames, {size_kb:.1f} KB)")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python build.py <profile.yaml>", file=sys.stderr)
        sys.exit(1)

    config_path = Path(sys.argv[1]).resolve()
    base_dir = config_path.parent
    with config_path.open() as f:
        config = yaml.safe_load(f)
    render(config, base_dir)


if __name__ == "__main__":
    main()
