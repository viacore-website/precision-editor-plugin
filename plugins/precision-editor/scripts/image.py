"""Prepare a photo for the website: fix rotation, resize, save as WebP under a NEW name.

  python3 image.py info FILE [FILE...]
  python3 image.py make SOURCE DEST.webp --width 1920 [--height 600 --fit cover] [--quality 82]

Needs Pillow (setup installs it: python3 -m pip install --user pillow pillow-heif).
iPhone HEIC photos work through pillow-heif, or through macOS's built-in `sips` as a fallback.
Refuses to overwrite an existing file: browsers cache images by filename, so a replaced
image must always get a new name.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("The photo tool is missing: run setup part 5 (it installs Pillow in ~/.precision-editor/venv).")
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF = True
except ImportError:
    HEIF = False


def open_any(path):
    if path.lower().endswith((".heic", ".heif")) and not HEIF:
        if not shutil.which("sips"):
            sys.exit("Can't read HEIC photos here: run setup part 5 (photo tool).")
        tmp = os.path.join(tempfile.mkdtemp(), "photo.jpg")
        subprocess.run(["sips", "-s", "format", "jpeg", path, "--out", tmp], check=True, capture_output=True)
        path = tmp
    return Image.open(path)


def info(files):
    for f in files:
        im = open_any(f)
        print("%s  %dx%d  %.0f KB" % (f, im.width, im.height, os.path.getsize(f) / 1024))


def make(a):
    if os.path.exists(a.dest):
        sys.exit("%s already exists. Use a new filename (browsers keep showing the old picture "
                 "if a file is replaced under the same name)." % a.dest)
    if not a.dest.lower().endswith(".webp"):
        sys.exit("The website uses .webp images: give the new file a .webp name.")
    im = ImageOps.exif_transpose(open_any(a.source))
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
    src_w, src_h = im.size
    notes = []
    if a.height and a.fit == "cover":
        scale = max(a.width / src_w, a.height / src_h)
        if scale > 1.05:
            notes.append("ENLARGED x%.1f from a %dx%d photo - it will look soft. Tell the person and suggest a "
                         "bigger original; mention it to Kyle if it is used." % (scale, src_w, src_h))
        im = ImageOps.fit(im, (a.width, a.height), Image.LANCZOS, centering=a.focus)
    else:
        box = (a.width, a.height or 100000)
        if im.width > box[0] or im.height > box[1]:
            im.thumbnail(box, Image.LANCZOS)
        elif im.width < a.width:
            notes.append("kept at %d wide because the photo is smaller than %d - name the file and its srcset "
                         "entry by its real width (%dw), or skip this size." % (im.width, a.width, im.width))
    os.makedirs(os.path.dirname(os.path.abspath(a.dest)), exist_ok=True)
    im.save(a.dest, "WEBP", quality=a.quality, method=6)
    print("saved %s  %dx%d  %.0f KB" % (a.dest, im.width, im.height, os.path.getsize(a.dest) / 1024))
    for n in notes:
        print("NOTE: " + n)


p = argparse.ArgumentParser()
sp = p.add_subparsers(dest="cmd", required=True)
i = sp.add_parser("info"); i.add_argument("files", nargs="+")
m = sp.add_parser("make"); m.add_argument("source"); m.add_argument("dest")
m.add_argument("--width", type=int, required=True); m.add_argument("--height", type=int)
m.add_argument("--fit", choices=("inside", "cover"), default="inside")
m.add_argument("--quality", type=int, default=82)
m.add_argument("--focus", type=lambda v: tuple(float(x) for x in v.split(",")), default=(0.5, 0.5),
               help="with --fit cover: the point to keep, as x,y from 0 to 1 (0.5,0.5 = centre; 0.5,0.8 = lower middle)")
a = p.parse_args()
info(a.files) if a.cmd == "info" else make(a)
