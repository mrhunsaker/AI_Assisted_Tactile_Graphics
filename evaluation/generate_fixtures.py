"""Generate the small, synthetic OCR evaluation images (no student data)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "generated"
FONT = ImageFont.load_default(size=42)

FIXTURES = [
    (("NORTH", "SOUTH", "PUMP", "VALVE 2"), ((120, 150), (120, 580), (650, 150), (650, 580))),
    (("INLET", "OUTLET", "FILTER", "FLOW"), ((100, 140), (700, 580), (420, 140), (420, 580))),
    (("BATTERY", "SWITCH", "MOTOR", "POWER"), ((100, 140), (700, 140), (100, 580), (700, 580))),
]


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for index, (labels, positions) in enumerate(FIXTURES, start=1):
        image = Image.new("RGB", (1000, 800), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((30, 30, 970, 770), outline="black", width=5)
        draw.line((180, 220, 820, 220), fill="black", width=5)
        draw.line((180, 600, 820, 600), fill="black", width=5)
        for label, position in zip(labels, positions, strict=True):
            draw.text(position, label, fill="black", font=FONT, stroke_width=1)
        image.save(OUTPUT / f"fixture-{index:03d}.png", format="PNG", optimize=True)


if __name__ == "__main__":
    main()
