"""Image derivatives from the D1 illustration (AD-12). Needs Pillow, the single documented dependency:

    pip install pillow
    python tools/images.py [--source PATH] [--out DIR]

`--source` defaults to public/assets/character/sneha-scene.webp (the committed 900x1200 scene). The
1086x1448 original is not committed; pass it locally for a sharper result. `--out` defaults to public/.

Writes (Story 2.6):
- og/sneha-og.jpg          1200x630 crop centred on her face and shoulders, no text, <=150 KB
- favicon.png              32x32 square face crop
- apple-touch-icon.png     180x180 square face crop
- favicon.ico              16x16 + 32x32 square face crop

Crop boxes are fractions of the source, so any resolution of the same illustration works. Run it once and
commit the outputs; CI never needs Pillow. Exits 1 with a message (and writes nothing) if the source is
missing, unreadable or narrower than 600 px, or if the OG JPEG cannot reach <=150 KB at quality >=60.
"""

from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = ROOT / "public" / "assets" / "character" / "sneha-scene.webp"
DEFAULT_OUT = ROOT / "public"

MIN_SOURCE_WIDTH = 600
OG_SIZE = (1200, 630)
OG_MAX_BYTES = 150 * 1024
QUALITY_START = 90
QUALITY_MIN = 60
QUALITY_STEP = 5

# Positions in the illustration, as fractions of its width / height.
OG_CENTRE_Y = 0.45  # between the face (~0.42) and the shoulders (~0.50)
FACE_CENTRE = (0.49, 0.415)  # centre of the face, glasses included
FACE_SIDE = 0.22  # side of the square face crop, as a fraction of the width (face + some hair)


class ImageError(Exception):
    """A problem the user must fix; main() prints it and exits 1."""


def load_source(path: Path) -> Image.Image:
    if not path.is_file():
        raise ImageError(f"source image not found: {path}")
    try:
        with Image.open(path) as im:
            im.load()
            img = im.convert("RGB")
    except Exception as exc:  # Pillow raises several types for unreadable files
        raise ImageError(f"cannot read source image {path}: {exc}") from exc
    if img.width < MIN_SOURCE_WIDTH:
        raise ImageError(f"source image {path} is {img.width} px wide; it must be at least {MIN_SOURCE_WIDTH} px")
    return img


def og_crop(img: Image.Image) -> Image.Image:
    """The widest 1200:630 band of the image, centred vertically on her face and shoulders, resized to 1200x630."""
    w, h = img.size
    crop_w = w
    crop_h = round(w * OG_SIZE[1] / OG_SIZE[0])
    if crop_h > h:  # a very wide source: use the full height instead
        crop_h = h
        crop_w = round(h * OG_SIZE[0] / OG_SIZE[1])
    left = (w - crop_w) // 2
    top = round(OG_CENTRE_Y * h - crop_h / 2)
    top = max(0, min(top, h - crop_h))
    return img.crop((left, top, left + crop_w, top + crop_h)).resize(OG_SIZE, Image.Resampling.LANCZOS)


def face_square(img: Image.Image, size: int) -> Image.Image:
    """A square crop around her face, resized to size x size."""
    w, h = img.size
    side = min(round(FACE_SIDE * w), w, h)
    cx, cy = FACE_CENTRE[0] * w, FACE_CENTRE[1] * h
    left = max(0, min(round(cx - side / 2), w - side))
    top = max(0, min(round(cy - side / 2), h - side))
    return img.crop((left, top, left + side, top + side)).resize((size, size), Image.Resampling.LANCZOS)


def encode_jpeg(img: Image.Image, max_bytes: int = OG_MAX_BYTES) -> tuple[bytes, int]:
    """JPEG bytes at the highest quality (90, 85, ... 60) that fits max_bytes, and that quality."""
    for quality in range(QUALITY_START, QUALITY_MIN - 1, -QUALITY_STEP):
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
        data = buf.getvalue()
        if len(data) <= max_bytes:
            return data, quality
    raise ImageError(f"OG image is still over {max_bytes // 1024} KB at JPEG quality {QUALITY_MIN}")


def png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def ico_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    face_square(img, 32).save(buf, "ICO", sizes=[(16, 16), (32, 32)])
    return buf.getvalue()


def build(source: Path) -> dict[str, bytes]:
    """Every output (path relative to the output dir -> bytes). Raises ImageError before anything is written."""
    img = load_source(source)
    og, _ = encode_jpeg(og_crop(img))
    return {
        "og/sneha-og.jpg": og,
        "favicon.png": png_bytes(face_square(img, 32)),
        "apple-touch-icon.png": png_bytes(face_square(img, 180)),
        "favicon.ico": ico_bytes(img),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Produce the OG image and favicons from the D1 illustration.")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="the illustration (default: %(default)s)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory (default: %(default)s)")
    args = parser.parse_args(argv)
    try:
        outputs = build(args.source)
    except ImageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for rel, data in outputs.items():
        path = args.out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(f"wrote {path} ({len(data) / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
