#!/usr/bin/env python3
"""Render 2x-supersampled slanted cursive RGBA PNG subtitle overlays (works without FFmpeg libass)."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def parse_rgba(value: str) -> tuple[int, int, int, int]:
    """Parse an 'r,g,b,a' (or 'r,g,b') string into a validated 4-tuple of 0-255 ints."""
    parts = [p.strip() for p in value.split(",")]
    if len(parts) == 3:
        parts.append("255")
    if len(parts) != 4:
        raise ValueError(f"Expected 3 or 4 comma-separated RGBA integers, got '{value}'")
    rgba = tuple(int(p) for p in parts)
    if any(c < 0 or c > 255 for c in rgba):
        raise ValueError(f"RGBA channel values must be in 0..255, got {rgba}")
    return rgba  # type: ignore[return-value]


def render_bottom_scrim(
    out_path: Path,
    width: int = 1280,
    height: int = 300,
    max_alpha: int = 148,
    rgb: tuple[int, int, int] = (6, 10, 18),
) -> None:
    """Render a smooth, borderless bottom cinema readability gradient PNG (0 -> max_alpha)."""
    if height < 1:
        raise ValueError(f"scrim height must be >= 1, got {height}")
    max_a = max(0, min(255, max_alpha))

    col = Image.new("RGBA", (1, height), (0, 0, 0, 0))
    px = col.load()
    denom = max(1, height - 1)
    r, g, b = rgb
    for y in range(height):
        t = y / denom
        alpha = int(round(max_a * (t ** 1.6)))
        px[0, y] = (r, g, b, alpha)

    scrim = col.resize((width, height), Image.Resampling.NEAREST)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scrim.save(str(out_path))


def render_line(
    text: str,
    out_path: Path,
    font_path: str,
    font_index: int = 2,
    width: int = 1280,
    height: int = 130,
    font_size: int = 48,
    spacing: int = 6,
    shear: float = 0.24,
    stroke_width: int = 0,
    stroke_color: tuple[int, int, int, int] = (12, 18, 28, 215),
) -> None:
    """Render a single subtitle line at 2x resolution with right-leaning italic shear, optional dark stroke, and soft shadow/glow."""
    w2, h2 = width * 2, height * 2
    font = ImageFont.truetype(font_path, font_size * 2, index=font_index)
    sp2 = spacing * 2
    sw2 = max(0, stroke_width) * 2

    widths = [max(font.getbbox(ch)[2] - font.getbbox(ch)[0], int(font_size * 0.6)) for ch in text]
    total_w = sum(widths) + sp2 * max(0, len(text) - 1)

    txt_img = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(txt_img)
    stroke_img = Image.new("RGBA", (w2, h2), (0, 0, 0, 0)) if sw2 > 0 else None
    stroke_draw = ImageDraw.Draw(stroke_img) if stroke_img is not None else None

    x = (w2 - total_w) // 2
    y = (h2 - int(font_size * 2.15)) // 2
    for ch, cw in zip(text, widths):
        if stroke_draw is not None:
            stroke_draw.text((x, y), ch, font=font, fill=stroke_color, stroke_width=sw2, stroke_fill=stroke_color)
        draw.text((x, y), ch, font=font, fill=(248, 250, 255, 242))
        x += cw + sp2

    affine = (1, shear, -shear * (h2 / 2), 0, 1, 0)
    sheared = txt_img.transform(
        (w2, h2),
        Image.Transform.AFFINE,
        affine,
        resample=Image.Resampling.BICUBIC,
    )
    sheared_stroke = (
        stroke_img.transform(
            (w2, h2),
            Image.Transform.AFFINE,
            affine,
            resample=Image.Resampling.BICUBIC,
        )
        if stroke_img is not None
        else None
    )

    fill_alpha = sheared.split()[3]
    shadow_alpha = sheared_stroke.split()[3] if sheared_stroke is not None else fill_alpha

    shadow = Image.new("RGBA", (w2, h2), (5, 10, 22, 0))
    shadow.putalpha(shadow_alpha.point(lambda a: int(a * 0.82)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))

    glow = Image.new("RGBA", (w2, h2), (220, 235, 255, 0))
    glow.putalpha(fill_alpha.point(lambda a: int(a * 0.35)))
    glow = glow.filter(ImageFilter.GaussianBlur(6))

    comp = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))
    comp.alpha_composite(shadow, (4, 6))
    comp.alpha_composite(glow, (0, 0))
    if sheared_stroke is not None:
        comp.alpha_composite(sheared_stroke, (0, 0))
    comp.alpha_composite(sheared, (0, 0))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    comp.resize((width, height), Image.Resampling.LANCZOS).save(str(out_path))


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch-render slanted calligraphy PNG subtitles from a text file (one line per cue).")
    parser.add_argument("--lines-file", required=True, help="UTF-8 text file, one subtitle line per row")
    parser.add_argument("--out-dir", required=True, help="Output directory for p01.png, p02.png, ...")
    parser.add_argument("--font", required=True, help="Path to TTF/TTC calligraphy font (e.g. Xingkai.ttc)")
    parser.add_argument("--font-index", type=int, default=2, help="TTC face index (e.g. 2 for Xingkai SC Light)")
    parser.add_argument("--prefix", default="p", help="Output filename prefix (default: p)")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=130)
    parser.add_argument("--font-size", type=int, default=48)
    parser.add_argument("--shear", type=float, default=0.24, help="Horizontal shear factor (~0.24 ≈ 13.5 deg italic slant)")
    parser.add_argument("--stroke-width", type=int, default=0, help="Dark ink outline width in output px (default: 0; e.g. 3 for bright snow)")
    parser.add_argument("--stroke-color", default="12,18,28,215", help="Stroke RGBA color as r,g,b,a (default: 12,18,28,215)")
    parser.add_argument("--scrim-out", default=None, help="Optional output PNG path for a smooth borderless bottom readability scrim")
    parser.add_argument("--scrim-height", type=int, default=300, help="Height in px for --scrim-out gradient PNG (default: 300)")
    parser.add_argument("--scrim-max-alpha", type=int, default=148, help="Bottom max alpha 0-255 for --scrim-out (default: 148 ≈ 58%%)")
    args = parser.parse_args()

    if args.stroke_width < 0:
        parser.error("--stroke-width must be >= 0")
    if args.scrim_height < 1:
        parser.error("--scrim-height must be >= 1")
    if not (0 <= args.scrim_max_alpha <= 255):
        parser.error("--scrim-max-alpha must be in 0..255")

    try:
        stroke_rgba = parse_rgba(args.stroke_color)
    except ValueError as exc:
        parser.error(f"Invalid --stroke-color: {exc}")

    lines = [ln.strip() for ln in Path(args.lines_file).read_text(encoding="utf-8").splitlines() if ln.strip()]
    out_dir = Path(args.out_dir)
    for idx, text in enumerate(lines, start=1):
        out_p = out_dir / f"{args.prefix}{idx:02d}.png"
        render_line(
            text=text,
            out_path=out_p,
            font_path=args.font,
            font_index=args.font_index,
            width=args.width,
            height=args.height,
            font_size=args.font_size,
            shear=args.shear,
            stroke_width=args.stroke_width,
            stroke_color=stroke_rgba,
        )
        print(f"Rendered {out_p.name}: {text}")

    if args.scrim_out:
        scrim_p = Path(args.scrim_out)
        render_bottom_scrim(
            out_path=scrim_p,
            width=args.width,
            height=args.scrim_height,
            max_alpha=args.scrim_max_alpha,
        )
        print(f"Rendered scrim {scrim_p} ({args.width}x{args.scrim_height}, max_alpha={args.scrim_max_alpha})")


if __name__ == "__main__":
    main()
