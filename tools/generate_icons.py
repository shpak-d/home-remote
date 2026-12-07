"""Generate original icons; Pillow is a development-only dependency."""

from pathlib import Path

from PIL import Image, ImageDraw

target = Path(__file__).resolve().parents[1] / "src/home_remote/static"
for size, name in [(180, "apple-touch-icon"), (192, "icon-192"), (512, "icon-512")]:
    scale = 4
    image = Image.new("RGB", (size * scale, size * scale), "#c7ee91")
    draw = ImageDraw.Draw(image)
    s = size * scale / 192
    box = lambda xy, factor=s: tuple(round(v * factor) for v in xy)
    draw.rounded_rectangle(
        box((47, 31, 145, 161)),
        radius=round(27 * s),
        outline="#202b1d",
        width=round(9 * s),
    )
    draw.line(box((48, 120, 144, 120)), fill="#202b1d", width=round(7 * s))
    draw.line(box((96, 120, 96, 159)), fill="#202b1d", width=round(7 * s))
    draw.ellipse(box((90, 69, 102, 81)), fill="#202b1d")
    image.resize((size, size), Image.Resampling.LANCZOS).save(target / f"{name}.png")
