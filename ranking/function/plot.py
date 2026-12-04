"""Render a shareable PNG with optional deployment artwork."""

import base64
from io import BytesIO

from django.conf import settings
from django.contrib.staticfiles import finders
from PIL import Image, ImageDraw, ImageFont

THEMES = {
    0: ("equal_love_back.png", 740, 3800, "生徒会長"),
    1: ("not_equal_me_back.png", 580, 4254, "日直"),
    2: ("nearly_equal_joy_back.png", 580, 4254, "委員長"),
    3: ("ikonoijoy_back.png", 740, 3800, "代表"),
}


def font_for(size):
    for path in (
        settings.RESULT_FONT,
        "Arial Unicode.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ):
        if path:
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def fit_text(draw, text, sizes, width):
    for size in sizes:
        font = font_for(size)
        if draw.textlength(text, font=font) <= width:
            return text, font
    lo, hi = 0, len(text)
    while lo < hi:
        middle = (lo + hi + 1) // 2
        if draw.textlength(text[:middle] + "…", font=font) <= width:
            lo = middle
        else:
            hi = middle - 1
    return text[:lo] + "…", font


def plot_rank(names, group, oshi):
    background, first_y, footer_y, label = THEMES.get(group, THEMES[3])
    path = finders.find(f"images/{background}")
    if path:
        with Image.open(path) as source:
            image = source.convert("RGB")
        draw = ImageDraw.Draw(image)
        for position, name in enumerate(names):
            text, font = fit_text(draw, name, (100, 90, 80, 50), 1250)
            draw.text(
                (776, first_y + 320 * position),
                text,
                font=font,
                anchor="mm",
                fill="black",
            )
        favorites = (
            oshi[group] if group < 3 else "\n".join(name for name in oshi if name)
        )
        draw.text(
            (110, footer_y), f"{label}：{favorites}", font=font_for(70), fill="black"
        )
    else:
        image = Image.new("RGB", (900, 230 + 72 * len(names)), "#fff8fa")
        draw = ImageDraw.Draw(image)
        draw.text((60, 48), "IKONOIJOY Ranking", font=font_for(52), fill="#582338")
        for position, name in enumerate(names, start=1):
            y = 125 + 72 * (position - 1)
            draw.line((60, y, 840, y), fill="#efcddd", width=2)
            draw.text((65, y + 13), f"{position:02}", font=font_for(31), fill="#965873")
            text, font = fit_text(draw, name, (38, 34, 29, 24), 705)
            draw.text((142, y + 11), text, font=font, fill="#321f28")
        favorites = " / ".join(name for name in oshi if name)
        if favorites:
            text, font = fit_text(draw, favorites, (28, 25, 22), 770)
            draw.text((65, 150 + 72 * len(names)), text, font=font, fill="#582338")

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")
