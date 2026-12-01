"""Deterministic SVG art using only Python's standard library. Python 3.9+.

Examples:
    python poster.py --style tides --seed 42 --output tides.svg
    python poster.py --style orbit --palette violet --title "AFTER HOURS"
"""
import argparse
import math
import random
from pathlib import Path
from xml.sax.saxutils import escape

PALETTES = {
    "mint": ("#0d1c23", "#c9eee2", "#72c6b2", "#efd2a0"),
    "violet": ("#171525", "#ebe3ff", "#9883d8", "#eab6c3"),
    "paper": ("#eee9df", "#223c42", "#679d9b", "#ba754c"),
}


def create_svg(style="tides", seed=42, palette="mint", title="SLOW SIGNALS"):
    """Return an SVG string. Same arguments always generate the same artwork."""
    if style not in ("tides", "orbit") or palette not in PALETTES:
        raise ValueError("Unknown style or palette")
    rng = random.Random(seed)
    bg, ink, color1, color2 = PALETTES[palette]
    phase = rng.random() * math.tau
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="960" viewBox="0 0 1440 960">',
             f'<rect width="1440" height="960" fill="{bg}"/>',
             '<defs><clipPath id="art"><rect x="60" y="210" width="1320" height="620" rx="4"/></clipPath>',
             f'<linearGradient id="lines"><stop stop-color="{color1}"/><stop offset="1" stop-color="{color2}"/></linearGradient></defs>',
             f'<text x="62" y="67" fill="{ink}" font-family="monospace" font-size="14" letter-spacing="4">HARNESS / GENERATIVE EDITIONS</text>',
             f'<text x="58" y="156" fill="{ink}" font-family="sans-serif" font-size="66" letter-spacing="-2">{escape(title[:28])}</text>',
             '<g clip-path="url(#art)" fill="none" stroke="url(#lines)" stroke-width="1.1">']
    if style == "tides":
        # Coherent nested sine waves: each row shares the same seed and field.
        for row in range(118):
            points = []
            for step in range(281):
                x = 40 + step * 4.9
                t = step / 280
                envelope = math.sin(math.pi * t) ** 2
                wave = math.sin(t * math.tau * 1.7 + row * .025 + phase)
                wave += .42 * math.sin(t * math.tau * 4 - row * .043)
                y = 250 + row * 4.7 + envelope * wave * 85
                points.append(f'{x:.2f},{y:.2f}')
            parts.append(f'<polyline points="{" ".join(points)}" opacity=".72"/>')
    else:
        # Rotated ellipses, laid out with slowly drifting centers and radii.
        for i in range(160):
            angle = i * 1.7 + phase * 20
            cx = 720 + 130 * math.sin(i * .025 + phase)
            cy = 520 + 45 * math.cos(i * .041)
            rx, ry = 210 + i * 1.1, 70 + i * .9
            parts.append(f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" transform="rotate({angle:.2f} {cx:.2f} {cy:.2f})" opacity=".55"/>')
    parts.extend(['</g>', f'<path d="M60 862 H1380" stroke="{ink}" opacity=".3"/>',
                  f'<text x="60" y="910" fill="{ink}" font-family="monospace" font-size="14" letter-spacing="2">{style.upper()} / SEED {seed} / PYTHON + MATH</text>',
                  f'<text x="1380" y="910" text-anchor="end" fill="{ink}" font-family="monospace" font-size="13">1440 : 960</text></svg>'])
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description="Create a local, editable SVG art poster.")
    parser.add_argument("--style", choices=["tides", "orbit"], default="tides")
    parser.add_argument("--palette", choices=list(PALETTES), default="mint")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--title", default="SLOW SIGNALS", help="Up to 28 characters; font is supplied by your device.")
    parser.add_argument("--output", type=Path, default=Path("poster.svg"))
    parser.add_argument("--force", action="store_true", help="Allow replacing the output file.")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".svg":
        parser.error("Output filename must end in .svg")
    data = create_svg(args.style, args.seed, args.palette, args.title)
    try:
        with args.output.open("w" if args.force else "x", encoding="utf-8", newline="\n") as file:
            file.write(data)
    except FileExistsError:
        parser.error("Output exists. Choose another name, or pass --force to replace it.")
    except OSError as error:
        parser.error(str(error))
    print(f"Created {args.output} ({len(data.encode('utf-8')):,} bytes). Open it in a browser.")


if __name__ == "__main__":
    main()
