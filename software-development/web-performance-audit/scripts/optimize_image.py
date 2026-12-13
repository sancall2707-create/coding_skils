#!/usr/bin/env python3
"""Optimalkan satu gambar ke ukuran render sebenarnya (CSS px x DPR).

Contoh:
  python3 optimize_image.py logo-fic.png --css 96 --dpr 3 --outdir /tmp/opt

Menulis <nama>-<px>.webp dan <nama>-<px>.png lalu mencetak ukuran byte.
Bandingkan hasil dengan ukuran asli; target <30 KB untuk logo.
"""
import argparse
import io
import os

from PIL import Image


def encode(im, fmt, **kw):
    buf = io.BytesIO()
    im.save(buf, fmt, **kw)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--css", type=int, required=True, help="lebar render CSS px")
    ap.add_argument("--dpr", type=float, default=3.0, help="devicePixelRatio (maks 3)")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--colors", type=int, default=128, help="palet PNG")
    args = ap.parse_args()

    px = min(int(round(args.css * min(args.dpr, 3))), 2048)
    im = Image.open(args.src).convert("RGBA")
    resized = im.resize((px, px), Image.LANCZOS)
    stem = os.path.splitext(os.path.basename(args.src))[0]
    os.makedirs(args.outdir, exist_ok=True)

    webp = encode(resized, "WEBP", quality=85, method=6)
    png = encode(resized.quantize(colors=args.colors), "PNG", optimize=True)

    for ext, data in (("webp", webp), ("png", png)):
        path = os.path.join(args.outdir, f"{stem}-{px}.{ext}")
        with open(path, "wb") as fh:
            fh.write(data)
        print(f"{path}: {len(data) / 1024:.1f} KB")
    print(f"asli: {os.path.getsize(args.src) / 1024:.1f} KB, render {px}x{px}")


if __name__ == "__main__":
    main()
