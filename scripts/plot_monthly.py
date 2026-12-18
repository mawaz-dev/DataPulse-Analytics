"""Generate an actual measured PNG from the verified SQL/Python analytics."""
import argparse
import math
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datapulse.analytics import report


def plot(result, output):
    months = result["monthly"]
    width, height = 1200, 640
    img = Image.new("RGB", (width, height), "#f5f7fa")
    draw = ImageDraw.Draw(img)
    font = lambda n: ImageFont.load_default(size=n)
    ink, gray, blue, green = "#17293e", "#50627a", "#2365b5", "#008474"
    draw.text((64, 43), "Monthly net revenue and gross profit", fill=ink, font=font(35))
    draw.text((66, 94), f"Verified fictional retail data | {result['kpis']['sales_lines']:,} sales lines | USD",
              fill=gray, font=font(20))
    for px, color, label in ((70, blue, "Net revenue"), (260, green, "Gross profit")):
        draw.line((px, 148, px + 34, 148), fill=color, width=5)
        draw.ellipse((px + 13, 143, px + 23, 153), fill=color)
        draw.text((px + 44, 137), label, fill=ink, font=font(18))
    left, right, top, bottom = 126, width - 60, 195, height - 117
    series = [("net_revenue_cents", blue), ("gross_profit_cents", green)]
    values = [m[k] for m in months for k, _ in series]
    peak, minval = max([0, *values]), min([0, *values])
    span = max(1, peak - minval)
    base = 10 ** max(0, math.floor(math.log10(span / 4)))
    step = max(base, math.ceil(span / 4 / base) * base)
    lo, hi = math.floor(minval / step) * step, max(step, math.ceil(peak / step) * step)
    x = lambda i: left + (right - left) * i / max(1, len(months) - 1)
    y = lambda v: bottom - (bottom - top) * (v - lo) / (hi - lo)
    for value in range(lo, hi + 1, step):
        yy = y(value)
        draw.line((left, yy, right, yy), fill="#d8e0e8", width=1)
        label = f"${value/100:,.0f}" if step >= 100 else f"${value/100:,.2f}"
        length = draw.textlength(label, font=font(15))
        draw.text((left - 13 - length, yy - 8), label, fill=gray, font=font(15))
    draw.line((left, top, left, bottom), fill="#9baec1", width=1)
    stride = max(1, math.ceil(len(months) / 8))
    indices = set(range(0, len(months), stride)) | {len(months)-1}
    for i in sorted(indices):
        label = months[i]["month"]
        tx = x(i) - draw.textlength(label, font=font(15)) / 2
        draw.text((tx, bottom + 15), label, fill=gray, font=font(15))
    for key, color in series:
        points = [(x(i), y(m[key])) for i, m in enumerate(months)]
        if len(points) > 1:
            draw.line(points, fill=color, width=4, joint="curve")
        for xx, yy in points:
            draw.ellipse((xx - 3.5, yy - 3.5, xx + 3.5, yy + 3.5), fill=color)
    draw.line((64, 582, width-64, 582), fill="#d8e0e8", width=1)
    draw.text((66, 597), "Synthetic only; returned units excluded from revenue/cost. Source SHA-256: " +
              result["source_sha256"][:16] + "...", fill=gray, font=font(15))
    with Path(output).open("xb") as f:
        img.save(f, format="PNG")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("database")
    p.add_argument("--output", required=True)
    a = p.parse_args()
    plot(report(a.database), a.output)


if __name__ == "__main__":
    main()
