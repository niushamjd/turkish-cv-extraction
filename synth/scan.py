"""Make image-only ("scanned") versions of generated CVs to test the OCR path.

Each page is rasterized and degraded, then wrapped in a PDF without a text layer:
- clean: 200 dpi, no noise
- light: 150 dpi, slight rotation, blur, JPEG
- heavy: 110 dpi, more rotation, stronger blur and noise, low-quality JPEG

    python -m synth.scan data/synth --level light --n 100     # -> data/synth/scan_light/<id>.pdf
"""

from __future__ import annotations

import argparse
import io
import json
import random
from pathlib import Path

import pymupdf as fitz
from PIL import Image, ImageFilter

LEVELS = {
    "clean": {"dpi": 200, "angle": 0.0, "blur": 0.0, "noise": 0, "jpeg": 95},
    "light": {"dpi": 150, "angle": 0.6, "blur": 0.6, "noise": 8, "jpeg": 70},
    "heavy": {"dpi": 110, "angle": 1.5, "blur": 1.0, "noise": 20, "jpeg": 40},
}


def degrade(img: Image.Image, level: dict, rng: random.Random) -> Image.Image:
    img = img.convert("L")
    if level["angle"]:
        img = img.rotate(rng.uniform(-level["angle"], level["angle"]), resample=Image.BICUBIC,
                         expand=False, fillcolor=255)
    if level["blur"]:
        img = img.filter(ImageFilter.GaussianBlur(level["blur"]))
    if level["noise"]:
        img = img.copy()
        px, (w, h) = img.load(), img.size
        for _ in range(w * h // 60):  # sparse speckle noise
            x, y = rng.randrange(w), rng.randrange(h)
            px[x, y] = max(0, min(255, px[x, y] + rng.randint(-8, 8) * level["noise"] // 2))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=level["jpeg"])
    return Image.open(io.BytesIO(buf.getvalue()))


def scan_pdf(src: Path, dst: Path, level: str, seed: int = 0) -> None:
    cfg, rng = LEVELS[level], random.Random(seed)
    out = fitz.open()
    with fitz.open(src) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=cfg["dpi"], colorspace=fitz.csGRAY)
            img = degrade(Image.frombytes("L", (pix.width, pix.height), pix.samples), cfg, rng)
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=cfg["jpeg"])
            new = out.new_page(width=page.rect.width, height=page.rect.height)
            new.insert_image(new.rect, stream=buf.getvalue())
    out.save(dst, garbage=4, deflate=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("--level", choices=LEVELS, default="light")
    ap.add_argument("--n", type=int, default=100, help="first n CVs of the manifest")
    args = ap.parse_args()
    out_dir = args.data_dir / f"scan_{args.level}"
    out_dir.mkdir(exist_ok=True)
    ids = [json.loads(l)["id"] for l in open(args.data_dir / "manifest.jsonl", encoding="utf-8")][: args.n]
    for i, cv_id in enumerate(ids):
        scan_pdf(args.data_dir / f"{cv_id}.pdf", out_dir / f"{cv_id}.pdf", args.level, seed=i)
    print(f"wrote {len(ids)} scanned PDFs to {out_dir}")


if __name__ == "__main__":
    main()
