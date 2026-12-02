"""Tests for tools/images.py. Run: python -m unittest discover -s tools -p "test_*.py".

Pillow is optional: CI has no Pillow, so every test is skipped there (the committed outputs are checked
by check_dist.py after the build instead).
"""

from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from PIL import Image

    import images  # noqa: E402
except ImportError:  # pragma: no cover - CI path
    Image = None  # type: ignore[assignment]
    images = None  # type: ignore[assignment]


def noise(size: tuple[int, int]) -> "Image.Image":
    """Random RGB noise: the worst case for JPEG size."""
    import os

    return Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3))


@unittest.skipUnless(Image is not None, "Pillow not installed")
class ImagesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def source(self, size: tuple[int, int], name: str = "src.png") -> Path:
        path = self.tmp / name
        Image.new("RGB", size, (120, 160, 90)).save(path)
        return path

    def run_main(self, *args: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return images.main(list(args))

    def test_og_crop_is_1200x630(self) -> None:
        for size in ((900, 1200), (1086, 1448), (3000, 1000)):
            self.assertEqual(images.og_crop(Image.new("RGB", size)).size, (1200, 630), size)

    def test_face_square_sizes(self) -> None:
        img = Image.new("RGB", (900, 1200))
        for n in (16, 32, 180):
            self.assertEqual(images.face_square(img, n).size, (n, n))

    def test_jpeg_loop_lowers_quality_until_it_fits(self) -> None:
        img = images.og_crop(Image.new("RGB", (900, 1200), (200, 100, 50)))
        data, quality = images.encode_jpeg(img)
        self.assertEqual(quality, images.QUALITY_START)  # a flat image fits at once
        self.assertLessEqual(len(data), images.OG_MAX_BYTES)
        busy = noise((1200, 630))
        best, q_best = images.encode_jpeg(busy, max_bytes=10**9)
        target = len(best) - 1  # just under the best quality: forces at least one step down
        data, quality = images.encode_jpeg(busy, max_bytes=target)
        self.assertLess(quality, q_best)
        self.assertLessEqual(len(data), target)

    def test_jpeg_loop_gives_up_below_quality_60(self) -> None:
        with self.assertRaises(images.ImageError):
            images.encode_jpeg(noise((1200, 630)), max_bytes=1024)

    def test_main_writes_every_output(self) -> None:
        out = self.tmp / "out"
        self.assertEqual(self.run_main("--source", str(self.source((900, 1200))), "--out", str(out)), 0)
        with Image.open(out / "og" / "sneha-og.jpg") as og:
            self.assertEqual((og.format, og.size), ("JPEG", (1200, 630)))
        self.assertLessEqual((out / "og" / "sneha-og.jpg").stat().st_size, images.OG_MAX_BYTES)
        with Image.open(out / "favicon.png") as fav:
            self.assertEqual(fav.size, (32, 32))
        with Image.open(out / "apple-touch-icon.png") as touch:
            self.assertEqual(touch.size, (180, 180))
        with Image.open(out / "favicon.ico") as ico:
            self.assertEqual(ico.format, "ICO")
            self.assertEqual(set(ico.info["sizes"]), {(16, 16), (32, 32)})

    def test_missing_source_exits_1_and_writes_nothing(self) -> None:
        out = self.tmp / "out"
        self.assertEqual(self.run_main("--source", str(self.tmp / "nope.webp"), "--out", str(out)), 1)
        self.assertFalse(out.exists())

    def test_narrow_source_exits_1_and_writes_nothing(self) -> None:
        out = self.tmp / "out"
        self.assertEqual(self.run_main("--source", str(self.source((599, 800))), "--out", str(out)), 1)
        self.assertFalse(out.exists())

    def test_unreadable_source_exits_1(self) -> None:
        bad = self.tmp / "bad.webp"
        bad.write_bytes(b"not an image")
        self.assertEqual(self.run_main("--source", str(bad), "--out", str(self.tmp / "out")), 1)


if __name__ == "__main__":
    unittest.main()
