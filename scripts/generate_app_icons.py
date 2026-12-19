"""Generate PWA app icons (512x512, 192x192, 180x180) with user's portrait inside a gold ring and 'Tab it' label."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
AVATAR_PATH = STATIC_DIR / "avatar.jpg"

BG_COLOR = (17, 17, 19, 255)        # #111113
GOLD_COLOR = (201, 169, 110, 255)   # #C9A96E
TEXT_COLOR = (250, 246, 238, 255)   # #FAF6EE


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/georgiab.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def build_icon(size: int) -> Image.Image:
    # Render at 2x for crisp anti-aliasing, then downsample with LANCZOS
    scale = 2
    s = size * scale
    canvas = Image.new("RGBA", (s, s), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    # Subtle outer hairline gold border (safe inside iOS/Android maskable zone)
    pad = int(s * 0.055)
    radius = int(s * 0.16)
    draw.rounded_rectangle(
        [pad, pad, s - pad, s - pad],
        radius=radius,
        outline=(201, 169, 110, 90),
        width=max(2, int(s * 0.006)),
    )

    # Circular portrait placed slightly above center to leave room for "Tab it"
    avatar_d = int(s * 0.56)
    cx = s // 2
    cy = int(s * 0.41)
    left = cx - avatar_d // 2
    top = cy - avatar_d // 2

    avatar = Image.open(AVATAR_PATH).convert("RGBA").resize((avatar_d, avatar_d), Image.Resampling.LANCZOS)
    mask = Image.new("L", (avatar_d, avatar_d), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.ellipse((0, 0, avatar_d - 1, avatar_d - 1), fill=255)
    canvas.paste(avatar, (left, top), mask)

    # Champagne gold ring around portrait
    ring_w = max(4, int(s * 0.018))
    draw.ellipse(
        (left - ring_w // 2, top - ring_w // 2, left + avatar_d + ring_w // 2, top + avatar_d + ring_w // 2),
        outline=GOLD_COLOR,
        width=ring_w,
    )

    # "Tab it" text centered below portrait
    font = load_font(int(s * 0.145))
    label = "Tab it"
    bbox = draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (s - tw) // 2 - bbox[0]
    ty = int(s * 0.755) - bbox[1]
    draw.text((tx, ty), label, font=font, fill=TEXT_COLOR)

    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    for size, filename in [(512, "icon-512.png"), (192, "icon-192.png"), (180, "apple-touch-icon.png")]:
        img = build_icon(size)
        out = STATIC_DIR / filename
        img.save(out, format="PNG")
        print(f"Saved {out} ({size}x{size})")


if __name__ == "__main__":
    main()
