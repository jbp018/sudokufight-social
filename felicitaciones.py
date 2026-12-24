"""
Tarjetas de felicitación (Navidad y Año Nuevo): valen como story de Instagram,
como estado de WhatsApp (9:16) y para enviar a grupos (4:5). Sin botón de
descarga: son un saludo, no un anuncio.

    python felicitaciones.py [carpeta_destino]
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import theme as T
from theme import GOLD, STEEL, WHITE, fit_font, font, glow, text_centered_y

HAT = T.DIR / "assets" / "gorro-papa-noel.png"
ANO = 2027

# Un sudoku resuelto de verdad: las casillas de las tarjetas salen de aquí, así
# que ni una fila ni una columna repite número.
GRID = ["534678912", "672195348", "198342567", "859761423", "426853791"]

GREEN, GREEN_DARK = "#1F7A4D", "#176040"
RED = "#C83C3A"


def _center(draw, text, fnt, y, fill):
    draw.text(((T.W - draw.textlength(text, font=fnt)) / 2, y), text, font=fnt, fill=fill)


def _cell(draw, x, y, size, fill, digit, ink, radius=14):
    draw.rounded_rectangle([x, y, x + size, y + size], radius=radius, fill=fill)
    if digit:
        f = font("segoeuib.ttf", int(size * 0.55))
        w = draw.textlength(digit, font=f)
        draw.text((x + (size - w) / 2, text_centered_y(draw, digit, f, y + size / 2)), digit, font=f, fill=ink)


def _header(img, draw, hat: bool):
    """Logo y nombre centrados; en Navidad, con el gorro de la app."""
    T.draw_header(img, draw, centered=True)
    if hat and HAT.exists():
        wf = font("segoeuib.ttf", 42)
        total = 90 + 16 + draw.textlength("SUDOKU ", font=wf) + draw.textlength("FIGHT", font=wf)
        x = int((T.W - total) / 2)
        h = Image.open(HAT).convert("RGBA")
        h = h.resize((64, round(h.height * 64 / h.width)), Image.LANCZOS)
        img.paste(h, (x - 10, T.TOP_SAFE - h.height // 2 - 2), h)


def _footer(draw, y):
    _center(draw, "sudokufight.es", font("seguisb.ttf", 34), y, STEEL)


def _snow(img, seed=11):
    footer = _layout()["footer"]
    rng = random.Random(seed)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(90):
        x, y, r = rng.randrange(T.W), rng.randrange(T.H), rng.choice((2, 3, 3, 4, 5, 7))
        alpha = rng.choice((50, 80, 120))
        if footer - 20 < y < footer + 65 and 340 < x < 740:  # la firma, sin copos encima
            continue
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, alpha))
    img.paste(layer, (0, 0), layer)


def _star(draw, cx, cy, r, fill):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    draw.polygon(pts, fill=fill)


def _layout():
    """Posiciones según formato: en 4:5 todo más junto y el árbol algo menor."""
    if T.H >= 1900:
        return {"title": 410, "art": 640, "sub": 1440, "footer": 1600, "cell": 92, "gap": 8}
    return {"title": 215, "art": 405, "sub": 1070, "footer": 1215, "cell": 80, "gap": 7}


def navidad(out: Path):
    img = T.new_canvas()
    halo = glow(T.W // 2, T.H // 2, 760, (30, 140, 80), max_alpha=120)
    img.paste(halo, (0, 0), halo)
    _snow(img)
    draw = ImageDraw.Draw(img)
    _header(img, draw, hat=True)
    L = _layout()
    title = "¡Feliz Navidad!"
    _center(draw, title, fit_font(draw, title, "segoeuib.ttf", 112, T.W - 100), L["title"], WHITE)

    size, gap = L["cell"], L["gap"]
    step = size + gap
    x0 = (T.W - (9 * step - gap)) / 2
    star_r = size * 0.62
    top = L["art"]
    halo2 = glow(T.W // 2, int(top + star_r), int(star_r * 2.6), (232, 160, 32), max_alpha=130)
    img.paste(halo2, (0, 0), halo2)
    draw = ImageDraw.Draw(img)
    _star(draw, T.W / 2, top + star_r, star_r, GOLD)

    # Adornos: (fila, columna) → color de la bola
    balls = {(1, 3): RED, (2, 6): GOLD, (3, 2): T.BLUE, (3, 5): RED, (4, 1): GOLD, (4, 4): T.BLUE, (4, 7): RED}
    y = top + star_r * 2 + gap
    for row in range(5):
        for col in range(4 - row, 5 + row):
            x = x0 + col * step
            ball = balls.get((row, col))
            fill = ball or (GREEN if (row + col) % 2 == 0 else GREEN_DARK)
            ink = T.NAVY_DARK if ball == GOLD else WHITE
            _cell(draw, x, y, size, fill, GRID[row][col], ink, radius=size // 2 if ball else 14)
        y += step
    _cell(draw, x0 + 4 * step, y, size, "#8A5A34", "", WHITE)

    sub = "Que estas fiestas todo encaje"
    _center(draw, sub, fit_font(draw, sub, "seguisb.ttf", 52, T.W - 120), L["sub"], GOLD)
    _footer(draw, L["footer"])
    img.save(out)


DIGITS = {
    "2": ["111", "001", "111", "100", "111"],
    "0": ["111", "101", "101", "101", "111"],
    "7": ["111", "001", "001", "001", "001"],
}


def _firework(draw, cx, cy, r, color, rays=14):
    for i in range(rays):
        a = 2 * math.pi * i / rays
        c, s = math.cos(a), math.sin(a)
        draw.line([cx + c * r * 0.38, cy + s * r * 0.38, cx + c * r * 0.82, cy + s * r * 0.82], fill=color, width=6)
        draw.ellipse([cx + c * r - 6, cy + s * r - 6, cx + c * r + 6, cy + s * r + 6], fill=color)


def ano_nuevo(out: Path):
    img = T.new_canvas()
    halo = glow(T.W // 2, T.H // 2, 760, (232, 160, 32), max_alpha=65)
    img.paste(halo, (0, 0), halo)
    _snow(img, seed=3)
    draw = ImageDraw.Draw(img)
    _header(img, draw, hat=False)
    tall = T.H >= 1900
    L = _layout()

    title = "¡Feliz Año Nuevo!"
    _center(draw, title, fit_font(draw, title, "segoeuib.ttf", 104, T.W - 100), L["title"], WHITE)

    size, gap = 58, 7
    step = size + gap
    width = 15 * step - gap
    x0 = (T.W - width) / 2
    y0 = 860 if tall else 590
    k = 0
    for row in range(5):
        col = 0
        for n, ch in enumerate(str(ANO)):
            for bit in DIGITS[ch][row]:
                x, y = x0 + col * step, y0 + row * step
                if bit == "1":
                    _cell(draw, x, y, size, GOLD, GRID[row][col % 9], T.NAVY_DARK, radius=12)
                    k += 1
                else:
                    _cell(draw, x, y, size, "#17283F", "", WHITE, radius=12)
                col += 1
            if n < 3:  # columna de separación
                _cell(draw, x0 + col * step, y0 + row * step, size, "#17283F", "", WHITE, radius=12)
                col += 1

    if tall:
        for args in ((230, 700, 110, RED), (850, 660, 85, T.BLUE), (790, 1310, 100, GOLD), (260, 1320, 70, "#3DAA6E")):
            _firework(draw, *args)
    else:
        for args in ((200, 480, 72, RED), (880, 470, 68, T.BLUE), (850, 1000, 55, GOLD), (220, 1000, 50, "#3DAA6E")):
            _firework(draw, *args)

    sub = "Que empiece tu mejor racha"
    _center(draw, sub, fit_font(draw, sub, "seguisb.ttf", 52, T.W - 120), L["sub"], GOLD)
    _footer(draw, L["footer"])
    img.save(out)


def main():
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else T.OUTPUT
    dest.mkdir(parents=True, exist_ok=True)
    for fmt, suffix in (("story", "estado"), ("post", "grupos")):
        T.set_format(fmt)
        navidad(dest / f"feliz_navidad_{suffix}.png")
        ano_nuevo(dest / f"feliz_{ANO}_{suffix}.png")
    T.set_format("story")
    print("Tarjetas en", dest)


if __name__ == "__main__":
    main()
