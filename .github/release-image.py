"""リリースに載せる画像（ロゴとバージョン番号）を作る。

使い方: python3 .github/release-image.py 0.5.0 出力先.png
メジャーかマイナーを上げたリリースで、ci.ymlが呼ぶ。Chromeの場所は環境変数CHROMEで変えられる。
"""
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
W, H = 1280, 480

# 数字の形。ロゴと同じ書体（M PLUS 1p Black、OFL）の輪郭で、値は（字の幅, 形）
GLYPHS = {
    "v": (123.2, "M61.8 -22H62.2L79 -104H118.6L87.6 0H35.6L4.6 -104H45Z"),
    ".": (77.2, "M16.6 0V-42H60.6V0Z"),
    "0": (132, "M111.2 -15.6Q96.4 2 66 2Q35.6 2 20.8 -15.6Q6 -33.2 6 -73Q6 -112.8 20.8 -130.4Q35.6 -148 66 -148Q96.4 -148 111.2 -130.4Q126 -112.8 126 -73Q126 -33.2 111.2 -15.6ZM51.5 -37.7Q56 -28 66 -28Q76 -28 80.5 -37.7Q85 -47.4 85 -73Q85 -98.6 80.5 -108.3Q76 -118 66 -118Q56 -118 51.5 -108.3Q47 -98.6 47 -73Q47 -47.4 51.5 -37.7Z"),
    "1": (132, "M54 -100H53.8L24 -72L12 -106L54 -146H96V0H54Z"),
    "2": (132, "M15 -32Q41.8 -52.2 55.2 -64.5Q68.6 -76.8 72.8 -84.2Q77 -91.6 77 -100Q77 -115 60 -115Q45 -115 21 -100L11 -132Q21.2 -138.8 36.8 -143.4Q52.4 -148 66 -148Q91 -148 104.5 -136.3Q118 -124.6 118 -104Q118 -87.6 107.6 -72.8Q97.2 -58 67 -32.4V-32H119V0H15Z"),
    "3": (132, "M78 -86H80Q96.4 -86 106.7 -75.1Q117 -64.2 117 -46Q117 -22.6 102.6 -10.3Q88.2 2 61 2Q34.2 2 11 -10L20.8 -40Q41.8 -29.6 57 -29.6Q67.2 -29.6 72.6 -33.7Q78 -37.8 78 -45Q78 -51 75.2 -54Q72.4 -57 64.7 -58.5Q57 -60 42 -60H34V-86L68 -113.6V-114H14V-146H115V-114L78 -86.4Z"),
    "4": (132, "M36 -57.4V-57H66V-100H65.6ZM104 -26V0H66V-26H2V-57L66 -146H104V-57H124V-26Z"),
    "5": (132, "M55 -93H55.4Q64 -96 72 -96Q95.2 -96 107.6 -84.1Q120 -72.2 120 -50Q120 2 56 2Q33 2 12 -6L20 -37.6Q40.4 -29.6 54 -29.6Q81 -29.6 81 -50Q81 -66 64 -66Q57.6 -66 50 -59H16L20 -146H113V-114H56Z"),
    "6": (132, "M86 -50Q86 -60.2 80.6 -66.1Q75.2 -72 66 -72Q56.8 -72 51.4 -66.1Q46 -60.2 46 -50Q46 -38.4 51.3 -32.2Q56.6 -26 66 -26Q75.4 -26 80.7 -32.2Q86 -38.4 86 -50ZM66 2Q39.2 2 23.6 -13.1Q8 -28.2 8 -56Q8 -98.6 31.2 -123.3Q54.4 -148 94 -148L101 -116Q80.4 -116 68.2 -110.1Q56 -104.2 49.8 -92.2L50.2 -91.8Q62.6 -98 76 -98Q124 -98 124 -50Q124 -26.6 107.8 -12.3Q91.6 2 66 2Z"),
    "7": (132, "M81 -113V-114H13V-146H119V-114Q102.8 -86.4 91 -60.7Q79.2 -35 67 0H24Q48.2 -62 81 -113Z"),
    "8": (132, "M6 -40Q6 -50.4 12 -58.3Q18 -66.2 32.8 -73.6V-74Q10 -88.2 10 -110Q10 -126.4 24.9 -137.2Q39.8 -148 66 -148Q92.2 -148 107.1 -137.2Q122 -126.4 122 -110Q122 -92.2 97.2 -78.8V-78.4Q126 -65.6 126 -40Q126 -20.8 110.2 -9.4Q94.4 2 66 2Q37.6 2 21.8 -9.4Q6 -20.8 6 -40ZM68 -88.4Q77.4 -92.8 80.7 -96.6Q84 -100.4 84 -106Q84 -112.4 79 -116.7Q74 -121 66 -121Q58 -121 53 -116.7Q48 -112.4 48 -106Q48 -100.4 52.1 -96.5Q56.2 -92.6 68 -88.4ZM61.4 -62.2Q51.4 -57 48.2 -52.6Q45 -48.2 45 -42Q45 -35 51.1 -30Q57.2 -25 66 -25Q74.8 -25 80.9 -30Q87 -35 87 -42Q87 -48.6 82.6 -52.5Q78.2 -56.4 61.4 -62.2Z"),
    "9": (132, "M46 -97Q46 -86.2 51.3 -80.1Q56.6 -74 66 -74Q75.4 -74 80.7 -80.1Q86 -86.2 86 -97Q86 -108 80.6 -114Q75.2 -120 66 -120Q56.8 -120 51.4 -114Q46 -108 46 -97ZM66 -148Q93 -148 108.5 -133Q124 -118 124 -91Q124 -47.6 100.3 -22.8Q76.6 2 36 2L29 -30Q50.6 -30 63.3 -35.8Q76 -41.6 82.2 -53.8L81.8 -54.2Q69.4 -48 56 -48Q8 -48 8 -97Q8 -119.4 24.1 -133.7Q40.2 -148 66 -148Z"),
}


def number(version):
    """番号を、ロゴと同じ19度に傾けた形にする。幅と一緒に返す"""
    x, out = 0, []
    for c in "v" + version:
        width, d = GLYPHS[c]
        out.append(f'<path transform="translate({x:g} 0)" d="{d}"/>')
        x += width
    return x, "".join(out)


def page(version):
    logo = (ROOT / "docs/logo.svg").read_text(encoding="utf-8")
    logo = re.sub(r'width="887" height="481"', 'x="70" y="80" width="590" height="320"', logo, count=1)
    width, paths = number(version)
    scale = min(1.0, 480 / width)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">'
           f'<rect width="{W}" height="{H}" fill="#fff"/>{logo}'
           f'<g fill="#c9302c" transform="translate(725 {240 + 73 * scale:g}) scale({scale:g}) skewX(-19)">{paths}</g></svg>')
    return f'<!doctype html><meta charset="utf-8"><style>body{{margin:0}}svg{{display:block}}</style>{svg}'


def main(version, out):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit(f"番号の形が違う: {version}")
    out = pathlib.Path(out).resolve()
    out.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        html = pathlib.Path(tmp, "image.html")
        html.write_text(page(version), encoding="utf-8")
        subprocess.run([os.environ.get("CHROME", "google-chrome"), "--headless", "--hide-scrollbars",
                        f"--user-data-dir={tmp}/chrome", f"--window-size={W},{H}", "--force-device-scale-factor=2",
                        f"--screenshot={out}", html.as_uri()], check=True, timeout=60)
    if not out.exists():
        sys.exit("画像ができなかった")


if __name__ == "__main__":
    main(*sys.argv[1:])
