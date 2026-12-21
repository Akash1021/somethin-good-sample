#!/usr/bin/env python3
"""
Builds images.json for the birthday website, and makes lightweight web copies
of your photos so the page stays smooth (phone photos are often 4000+ pixels wide).

Folder layout (next to this script):

    images/
        nega/       photos of Nega
        friends/    friends and family photos
        candids/    candid shots

Run:   python generate_images.py

Your originals are never changed. Lighter copies go in a new folder called
images_web/ and the website uses those. This needs Pillow:

    pip install pillow

Without Pillow the script still works, it just points at your originals.
Use --no-optimize to skip making copies.
"""

import json
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:  # optional
    Image = None

ROOT = Path(__file__).resolve().parent
IMAGES_DIR = ROOT / "images"
WEB_DIR = ROOT / "images_web"
OUTPUT = ROOT / "images.json"

SECTIONS = ["nega", "friends", "candids"]
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".jfif"}

FULL_SIZE = 1800    # longest side of the picture shown when expanded
THUMB_SIZE = 720    # longest side of the picture shown in the slideshow
QUALITY = 82


def natural_key(path: Path):
    """Sort 2.jpg before 10.jpg."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path.name)]


def make_copy(source: Path, target: Path, max_side: int) -> bool:
    """Write a resized JPEG. Skips work if the copy is already up to date."""
    if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
        return True
    try:
        with Image.open(source) as im:
            im = ImageOps.exif_transpose(im)            # respect phone rotation
            if im.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", im.size, (255, 255, 255))
                im = im.convert("RGBA")
                bg.paste(im, mask=im.getchannel("A"))
                im = bg
            else:
                im = im.convert("RGB")
            im.thumbnail((max_side, max_side), Image.LANCZOS)
            target.parent.mkdir(parents=True, exist_ok=True)
            im.save(target, "JPEG", quality=QUALITY, optimize=True, progressive=True)
        return True
    except Exception as error:  # unreadable file, unsupported format, etc.
        print(f"  could not optimise {source.name}: {error}")
        return False


def main() -> int:
    optimize = "--no-optimize" not in sys.argv
    if optimize and Image is None:
        print("Pillow isn't installed, so photos won't be resized. For a smoother site run:")
        print("    pip install pillow\n")
        optimize = False

    if not IMAGES_DIR.is_dir():
        print(f"Couldn't find the 'images' folder at {IMAGES_DIR}")
        print("Create images/nega, images/friends and images/candids, then add your photos.")
        return 1

    result = {}

    for section in SECTIONS:
        folder = IMAGES_DIR / section
        folder.mkdir(exist_ok=True)

        files = sorted(
            (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS),
            key=natural_key,
        )

        entries = []
        for file in files:
            original = file.relative_to(ROOT).as_posix()

            # animated GIFs are left alone
            if optimize and file.suffix.lower() != ".gif":
                name = f"{file.stem}-{file.suffix[1:].lower()}.jpg"
                full = WEB_DIR / section / name
                thumb = WEB_DIR / section / "thumbs" / name
                if make_copy(file, full, FULL_SIZE) and make_copy(file, thumb, THUMB_SIZE):
                    entries.append({
                        "src": full.relative_to(ROOT).as_posix(),
                        "thumb": thumb.relative_to(ROOT).as_posix(),
                    })
                    continue

            entries.append(original)

        result[section] = entries
        print(f"{section:<8} {len(files)} photo(s)")

    loose = [p.name for p in IMAGES_DIR.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS]
    if loose:
        print(f"\nNote: {len(loose)} photo(s) sit directly in images/ and were skipped.")
        print("Move them into images/nega, images/friends or images/candids.")

    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWrote {OUTPUT.name}" + (" (using optimised copies in images_web/)" if optimize else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())