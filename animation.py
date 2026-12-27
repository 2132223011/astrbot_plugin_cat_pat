"""Place a QQ portrait between the background and foreground of 猫猫虫拍拍."""

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, ImageSequence

TEMPLATE = Path(__file__).with_name("template.gif")
AA = Image.Resampling.LANCZOS
HITS = {3, 5, 7, 9, 11}

# centre x, centre y, width, height, tilt in degrees. The bottom edge stays
# on the ground while the portrait expands sideways under the swatter.
AIR = [(86, 237, 125, 120, 9), (85, 235, 120, 125, 5), (86, 239, 118, 127, 1)]
PRESSED = (109, 372, 154, 66, -5)
UP = (105, 355, 115, 102, -2)
FINISH = [(111, 361, 120, 91, 3), (112, 366, 129, 81, -4),
          (113, 368, 134, 77, 6), (110, 368, 134, 77, -6)]
POSES = AIR + [PRESSED if i in HITS else UP for i in range(3, 12)] + FINISH

# Foreground outlines in the original 480 px coordinates. Only these parts
# of the swatter and the final bumps overlap the moving portrait.
SWATTER = [
    (73, 347), (76, 331), (89, 310), (99, 296), (114, 314),
    (146, 327), (169, 321), (180, 312), (195, 323), (195, 339),
    (183, 343), (173, 352), (152, 358), (139, 358), (137, 363),
    (116, 361), (94, 356),
]
BUMPS = {
    12: [(100, 321), (98, 310), (106, 305), (128, 305), (134, 315),
         (131, 329), (123, 328), (111, 329), (105, 331)],
    13: [(100, 329), (101, 302), (106, 296), (129, 296), (133, 326),
         (129, 336), (117, 334), (104, 335)],
    14: [(100, 331), (104, 297), (112, 293), (133, 296), (137, 327),
         (133, 343), (120, 341), (107, 344)],
    15: [(99, 332), (103, 299), (115, 294), (131, 297), (139, 329),
         (135, 342), (120, 340), (105, 343)],
}


def _avatar(data: bytes) -> Image.Image:
    with Image.open(BytesIO(data), formats=("PNG", "JPEG", "GIF", "WEBP")) as src:
        if src.width * src.height > 4_000_000:
            raise ValueError("avatar too large")
        square = ImageOps.fit(ImageOps.exif_transpose(src).convert("RGBA"),
                              (320, 320), method=AA)
    portrait = Image.new("RGB", square.size, "white")
    portrait.paste(square, mask=square.getchannel("A"))
    return portrait


def _badge(avatar, width, height, angle):
    # Rotate the photo inside the rim, then squash both together.
    tile = avatar.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor="white")
    rim = Image.new("RGBA", (336, 336))
    draw = ImageDraw.Draw(rim)
    draw.ellipse((0, 0, 335, 335), fill="#383747")
    draw.ellipse((11, 11, 324, 324), fill="white")
    mask = Image.new("L", tile.size)
    ImageDraw.Draw(mask).ellipse((8, 8, 311, 311), fill=255)
    rim.paste(tile, (8, 8), mask)
    return rim.resize((width, height), AA)


def _composite(source, index, badge, shadow, palette):
    x, y, w, h, _ = POSES[index]
    canvas = source.convert("RGB")
    # Sample clean paper from the same frame. Leave the moving paw, speed
    # lines, rising steam and airborne ground shadow outside the cutout.
    if index < 3:
        region = [(12, 169), (124, 169), (128, 192), (158, 219),
                  (162, 294), (12, 294)]
    else:
        region = [(20, 298), (175, 298), (193, 340), (193, 420), (20, 420)]
    erase = Image.new("L", source.size)
    ImageDraw.Draw(erase).polygon(region, fill=255)
    left, top, right, bottom = erase.getbbox()
    paper = source.crop((0, 0, right-left, bottom-top))
    box = (left, top, right, bottom)
    canvas.paste(paper, box, erase.crop(box))
    if index >= 3:
        canvas.paste(shadow.resize((w+4, 24), Image.Resampling.NEAREST), (x-w//2-2, 390))
    canvas.paste(badge, (x-w//2, y-h//2), badge)
    if index >= 14:
        # A short ring of vibration marks, just outside the compressed rim.
        draw = ImageDraw.Draw(canvas)
        for dx, dy in [(-81, 7), (-76, -20), (-62, -40), (-38, -54),
                       (38, -54), (62, -40), (76, -20), (81, 7)]:
            u, v = x+dx, y+dy+(index-14)*4
            draw.ellipse((u-2, v-2, u+1, v+1), "#484855")

    # Preserve the template indices outside the moving area. Quantizing
    # those pixels against avatar colours could change the original art.
    output = source.copy()
    output.putpalette(palette.getpalette())
    area = (0, 165, 165, 306) if index < 3 else (0, 295, 196, 424)
    output.paste(canvas.crop(area).quantize(palette=palette, dither=Image.Dither.NONE), area)
    overlay = SWATTER if index in HITS else BUMPS.get(index)
    if overlay:
        foreground = Image.new("L", source.size)
        ImageDraw.Draw(foreground).polygon(overlay, fill=255)
        output.paste(source, (0, 0), foreground)
    return output


def render_gif(data: bytes) -> bytes:
    avatar = _avatar(data)
    badges = {}
    frames, durations = [], []
    with Image.open(TEMPLATE) as gif:
        if gif.size != (480, 480) or gif.n_frames != len(POSES):
            raise RuntimeError("Unexpected template dimensions or frame count")
        shadow = gif.convert("RGB").crop((56, 394, 133, 419))
        # The supplied GIF uses 64 palette entries. Reserve those colours
        # across the loop so the unchanged areas stay stable between frames.
        original = Image.new("P", (1, 1))
        original.putpalette(gif.getpalette())
        palette = Image.new("P", (1, 1))
        palette.putpalette(original.getpalette() + avatar.quantize(192).getpalette()[:576])
        for i, frame in enumerate(ImageSequence.Iterator(gif)):
            shape = POSES[i][2:]
            if shape not in badges:
                badges[shape] = _badge(avatar, *shape)
            source = frame.convert("RGB").quantize(palette=original, dither=Image.Dither.NONE)
            frames.append(_composite(source, i, badges[shape], shadow, palette))
            durations.append(frame.info["duration"])
    out = BytesIO()
    frames[0].save(out, "GIF", save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, disposal=1, optimize=False)
    return out.getvalue()
