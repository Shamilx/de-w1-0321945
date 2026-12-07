"""Terminal çıxışını PNG ekran görüntüsünə çevirir.

Pillow və Windows-un Consolas şrifti istifadə olunur. Consolas Azərbaycan
hərflərini (ə, ı, ş, ç, ğ, ö, ü) dəstəkləyir, ona görə çıxış oxunaqlı olur.

İstifadə:
    python tools/render_terminal.py screenshots/03_stream.txt
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_PATH = Path(r"C:\Windows\Fonts\consola.ttf")
BOLD_FONT_PATH = Path(r"C:\Windows\Fonts\consolab.ttf")

BACKGROUND_COLOR = (12, 12, 12)
TITLE_BAR_COLOR = (45, 45, 48)
DEFAULT_TEXT_COLOR = (220, 220, 220)
PROMPT_COLOR = (241, 196, 15)
DETAIL_COLOR = (170, 170, 170)
SUCCESS_COLOR = (120, 220, 140)


def render_terminal_text(
    text_path: Path,
    output_path: Path,
    title: str = "Windows PowerShell",
) -> None:
    text = text_path.read_text(encoding="utf-8-sig")
    text = text.replace("\t", "    ").rstrip()
    lines = text.splitlines() or [""]

    font_size = 16
    line_height = font_size + 6
    title_height = 34
    padding = 16

    regular_font = ImageFont.truetype(str(FONT_PATH), font_size)
    title_font = ImageFont.truetype(str(BOLD_FONT_PATH), 14)

    max_line_width = max(
        regular_font.getlength(line) for line in lines
    )
    width = max(900, int(max_line_width) + padding * 2 + 8)
    height = title_height + padding + line_height * len(lines) + padding

    image = Image.new("RGB", (width, height), BACKGROUND_COLOR)
    drawer = ImageDraw.Draw(image)

    # Pəncərə başlığı
    drawer.rectangle([0, 0, width, title_height], fill=TITLE_BAR_COLOR)
    drawer.text((12, 8), title, font=title_font, fill=(225, 225, 225))
    drawer.text(
        (width - 128, 8),
        "—  □  ×",
        font=title_font,
        fill=(180, 180, 180),
    )

    current_y = title_height + padding
    for line in lines:
        if line.startswith("PS "):
            color = PROMPT_COLOR
        elif line.startswith("  "):
            color = DETAIL_COLOR
        elif "eyni: True" in line or "eyni:          True" in line:
            color = SUCCESS_COLOR
        else:
            color = DEFAULT_TEXT_COLOR

        drawer.text((padding, current_y), line, font=regular_font, fill=color)
        current_y += line_height

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", type=Path, help=".txt terminal çıxışı")
    parser.add_argument("--out", type=Path, default=None, help=".png çıxışı")
    parser.add_argument("--title", default="Windows PowerShell")
    arguments = parser.parse_args()

    output_path = arguments.out or arguments.text.with_suffix(".png")
    render_terminal_text(arguments.text, output_path, arguments.title)
    print(f"{arguments.text} -> {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
