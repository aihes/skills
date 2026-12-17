#!/usr/bin/env python3
"""Render 2x-supersampled slanted cursive RGBA PNG subtitle overlays (works without FFmpeg libass)."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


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
) -> None:
    """Render a single subtitle line at 2x resolution with right-leaning italic shear and soft shadow/glow."""
    w2, h2 = width * 2, height * 2
    font = ImageFont.truetype(font_path, font_size * 2, index=font_index)
    sp2 = spacing * 2

    widths = [max(font.getbbox(ch)[2] - font.getbbox(ch)[0], int(font_size * 0.6)) for ch in text]
    total_w = sum(widths) + sp2 * max(0, len(text) - 1)

    txt_img = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(txt_img)
    x = (w2 - total_w) // 2
    y = (h2 - int(font_size * 2.15)) // 2
    for ch, cw in zip(text, widths):
        draw.text((x, y), ch, font=font, fill=(248, 250, 255, 242))
        x += cw + sp2

    sheared = txt_img.transform(
        (w2, h2),
        Image.Transform.AFFINE,
        (1, shear, -shear * (h2 / 2), 0, 1, 0),
        resample=Image.Resampling.BICUBIC,
    )

    alpha = sheared.split()[3]
    shadow = Image.new("RGBA", (w2, h2), (5, 10, 22, 0))
    shadow.putalpha(alpha.point(lambda a: int(a * 0.82)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))

    glow = Image.new("RGBA", (w2, h2), (220, 235, 255, 0))
    glow.putalpha(alpha.point(lambda a: int(a * 0.35)))
    glow = glow.filter(ImageFilter.GaussianBlur(6))

    comp = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))
    comp.alpha_composite(shadow, (4, 6))
    comp.alpha_composite(glow, (0, 0))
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
    args = parser.parse_args()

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
        )
        print(f"Rendered {out_p.name}: {text}")


if __name__ == "__main__":
    main()
