import os, sys
from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(here, "AppIconShells.ico")
EXTS = (".png", ".jpg", ".jpeg", ".jfif", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico")

files = [f for f in os.listdir(here) if os.path.isfile(os.path.join(here, f))]
images = [f for f in files if os.path.splitext(f)[1].lower() in EXTS]


def stem(f):
    return os.path.splitext(f)[0].lower().replace(" ", "").replace("_", "")


src = None
for test in (lambda f: stem(f) == "appiconshells",
             lambda f: "appicon" in stem(f),
             lambda f: "shell" in stem(f) and "busuko" not in stem(f)):
    hits = sorted([f for f in images if test(f)], key=lambda f: f.lower().endswith(".ico"))
    if hits:
        src = hits[0]
        break

if src is None:
    print("Couldn't find your icon picture in:", here)
    print("\nPicture files I can see here:")
    for f in sorted(images):
        print("   ", f)
    print("\nRename your icon picture to AppIconShells (any picture type) and run this again.")
    sys.exit(1)

path = os.path.join(here, src)
im = Image.open(path)
im.load()
im = im.convert("RGBA")
side = max(im.size)
canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
canvas.save(OUT, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print("Made AppIconShells.ico from", src)
