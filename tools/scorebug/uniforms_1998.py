"""Looks at the 1998 uniform drawings, in memory only, and saves them as one sheet.

Usage: uv run python tools/scorebug/uniforms_1998.py OUT.png

It gets the drawings from gridiron-uniforms.com, and prints each one's main colors.
"""
import io, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
CODES = {"49ers": "SF", "bears": "CHI", "bengals": "CIN", "bills": "BUF", "broncos": "DEN", "buccaneers": "TB", "cardinals": "ARZ ARI", "chargers": "SD", "chiefs": "KC", "colts": "IND", "cowboys": "DAL", "dolphins": "MIA", "eagles": "PHI", "falcons": "ATL", "giants": "NYG", "jaguars": "JAX JAC", "jets": "NYJ", "lions": "DET", "oilers": "TEN", "packers": "GB", "panthers": "CAR", "patriots": "NE", "raiders": "OAK", "rams": "STL", "ravens": "BAL", "redskins": "WAS", "saints": "NO", "seahawks": "SEA", "steelers": "PIT", "vikings": "MIN"}
def get(year, code, n):
    url = f"https://www.gridiron-uniforms.com/GUD/images/singles/th/{year}_{code}_{n}.png"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r: return Image.open(io.BytesIO(r.read())).convert("RGBA")
    except Exception: return None
def team(item):
    name, codes = item; found = []
    for code in codes.split():
        for n in (1, 2, 3):
            im = get(1998, code, n)
            if im: found.append((f"98 {code} {n}", im))
    if name == "oilers":
        for n in (1, 2, 3):
            im = get(1997, "TEN", n)
            if im: found.append((f"97 TEN {n}", im))
    return name, found
with ThreadPoolExecutor(4) as pool: teams = list(pool.map(team, [*CODES.items(), ("browns", "CLE")]))
sheet = []
for name, found in teams:
    for label, im in found:
        a = np.asarray(im).reshape(-1, 4); p = a[a[:, 3] > 250][:, :3]
        u, c = np.unique(p, axis=0, return_counts=True); order = np.argsort(-c)[:6]
        print(f"{name:11}{label:10}", [(tuple(int(v) for v in u[i]), round(100 * c[i] / len(p))) for i in order]); sheet.append((name + " " + label, im))
if sheet:
    W = max(i.width for _, i in sheet) + 6; H = max(i.height for _, i in sheet) + 18; cols = max(1, 1800 // W)
    out = Image.new("RGB", (cols * W, -(-len(sheet) // cols) * H), (120, 120, 120)); d = ImageDraw.Draw(out)
    for k, (label, im) in enumerate(sheet): x, y = k % cols * W, k // cols * H; out.paste(im, (x, y + 14), im); d.text((x, y), label, fill="white")
    out.save(sys.argv[1]); print(out.size)
