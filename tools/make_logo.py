"""
Рисует логотип CodeCell: контур скруглённого квадрата со знаком >_ внутри
(так выглядит приглашение командной строки: "здесь пишут код")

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

    # контур квадрата со скруглёнными углами, отступ от краёв 10%
    margin = n * 0.1
    box = [margin, margin, n - margin, n - margin]
    d.rounded_rectangle(box, radius=int(n * 0.08), outline=ACCENT, width=int(n * 0.08))

    # знак >_ по центру, чуть выше середины: подчёркивание визуально тянет вниз
    font = ImageFont.truetype(FONT_FILE, int(n * 0.36))
    d.text((n / 2, n * 0.47), ">_", font=font, fill=ACCENT, anchor="mm")

    return img.resize((SIZE, SIZE), Image.LANCZOS)


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
    draw_logo().save(OUT_FILE)
    print("Logo saved:", OUT_FILE)
