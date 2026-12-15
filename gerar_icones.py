"""Gera os icones e imagens dos avisos em assets/ (rodar uma vez; ja rodado)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: F401

A = Path(__file__).resolve().parent / "assets"
A.mkdir(exist_ok=True)
FONTE = "C:/Windows/Fonts/segoeuib.ttf"
VERMELHO = (229, 57, 53)
ESCURO = (32, 33, 36)


def base(tam, cor=ESCURO):
    im = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, tam - 1, tam - 1), radius=tam // 5, fill=cor)
    return im


def rec(tam=256):
    im = base(tam)
    d = ImageDraw.Draw(im)
    m = tam * 0.18
    d.ellipse((m, m, tam - m, tam - m), outline=(255, 255, 255), width=max(2, tam // 22))
    m2 = tam * 0.31
    brilho = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(brilho).ellipse((m2 - 8, m2 - 8, tam - m2 + 8, tam - m2 + 8), fill=VERMELHO + (150,))
    im = Image.alpha_composite(im, brilho.filter(ImageFilter.GaussianBlur(tam // 25)))
    ImageDraw.Draw(im).ellipse((m2, m2, tam - m2, tam - m2), fill=VERMELHO)
    return im


def parado(tam=256):
    im = base(tam)
    d = ImageDraw.Draw(im)
    m = tam * 0.32
    d.rounded_rectangle((m, m, tam - m, tam - m), radius=tam // 18, fill=(255, 255, 255))
    return im


def pronto(tam=256):
    im = base(tam, (46, 125, 50))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = tam * 0.27, tam * 0.2, tam * 0.73, tam * 0.8
    d.rounded_rectangle((x0, y0, x1, y1), radius=tam // 20, fill=(255, 255, 255))
    for i, frac in enumerate((0.34, 0.45, 0.56, 0.67)):
        y = tam * frac
        fim = x1 - tam * (0.18 if i == 3 else 0.07)
        d.rounded_rectangle((x0 + tam * 0.07, y, fim, y + tam * 0.04), radius=4, fill=(46, 125, 50))
    return im


def erro(tam=256):
    im = base(tam, (198, 40, 40))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONTE, int(tam * 0.62))
    d.text((tam / 2, tam / 2), "!", font=f, fill="white", anchor="mm")
    return im


rec().save(A / "app.png")
rec().save(A / "app.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])
rec().save(A / "gravando.png")
parado().save(A / "parado.png")
pronto().save(A / "pronto.png")
erro().save(A / "erro.png")
print("ok", sorted(p.name for p in A.iterdir()))
