"""
Рисует логотип WebShield: контур щита с буквой W внутри

Запуск из корня проекта (нужен только если захочешь поменять логотип):
    python -m tools.make_logo

Результат: client/assets/logo.png, 256x256 пикселей, прозрачный фон
Программа уменьшает картинку до нужного размера сама (CTkImage)
"""

import os

from PIL import Image, ImageDraw, ImageFont

ACCENT = "#0F6B5A"
SIZE = 256
# рисуем в 4 раза крупнее и потом уменьшаем: так края получаются гладкими
SCALE = 4

FONT_FILE = os.path.join("client", "fonts", "SpaceGrotesk-Bold.ttf")
OUT_FILE = os.path.join("client", "assets", "logo.png")


def draw_logo():
    n = SIZE * SCALE
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # щит: прямой верх, прямые бока до середины, внизу острый угол
    left, right = n * 0.12, n * 0.88
    top, bottom = n * 0.06, n * 0.94
    middle = top + (bottom - top) * 0.55
    shield = [(left, top), (right, top), (right, middle), (n / 2, bottom), (left, middle)]
    d.polygon(shield, outline=ACCENT, width=int(n * 0.08))

    # буква W по центру верхней части щита
    font = ImageFont.truetype(FONT_FILE, int(n * 0.38))
    d.text((n / 2, n * 0.41), "W", font=font, fill=ACCENT, anchor="mm")

    return img.resize((SIZE, SIZE), Image.LANCZOS)


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
    draw_logo().save(OUT_FILE)
    print("Logo saved:", OUT_FILE)
