"""Our plain text score, drawn with the overlay's own rules, but in memory."""
import ctypes
from ctypes import wintypes as w
import numpy as np
from PIL import Image, ImageDraw
from athc.scorebug import overlay as o
g = ctypes.WinDLL("gdi32")
for f in (g.CreateCompatibleDC, g.CreateDIBSection, g.CreateFontW, g.SelectObject): f.restype = ctypes.c_void_p
g.CreateDIBSection.argtypes = [ctypes.c_void_p, ctypes.c_void_p, w.UINT, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, w.DWORD]
g.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]; g.TextOutW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, w.LPCWSTR, ctypes.c_int]
g.SetBkMode.argtypes = [ctypes.c_void_p, ctypes.c_int]; g.SetTextColor.argtypes = [ctypes.c_void_p, w.DWORD]; g.GetTextExtentPoint32W.argtypes = [ctypes.c_void_p, w.LPCWSTR, ctypes.c_int, ctypes.c_void_p]
class BMI(ctypes.Structure): _fields_ = [("size", w.DWORD), ("w", w.LONG), ("h", w.LONG), ("planes", w.WORD), ("bits", w.WORD), ("rest", w.DWORD * 6)]
def draw_plain(d, height, back):
    W = 1400; dc = g.CreateCompatibleDC(None); bits = ctypes.c_void_p(); bmi = BMI(40, W, -height, 1, 32); g.SelectObject(dc, g.CreateDIBSection(dc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)); g.SetBkMode(dc, 1)
    a = np.frombuffer((ctypes.c_ubyte * (W * height * 4)).from_address(bits.value), np.uint8).reshape(height, W, 4); a[..., :3] = back[::-1]
    font = lambda name, px, bold: g.CreateFontW(-px, 0, 0, 0, 700 if bold else 400, 0, 0, 0, 1, 0, 0, 4, 0, name)
    line = round(height * o.FIRST_LINE); names, points, clock = font("Segoe UI Semibold", round(line * .6), False), font("Segoe UI", round(line * .75), True), font("Segoe UI Semibold", round(line * .5), False)
    edge = max(round(line / 15), 1); gap = round(line * .35); margin = 2 * edge; size = round(line * .34); step = round(size * 1.25); row = step * (o.TIMEOUTS - 1) + size
    def extent(f, t): g.SelectObject(dc, f); s = w.SIZE(); g.GetTextExtentPoint32W(dc, t, len(t), ctypes.byref(s)); return s.cx, s.cy
    def write(x, y, t, color, f):
        _, h = extent(f, t); r, gr, b = (int(color[k:k + 2], 16) for k in (1, 3, 5)); y -= h // 2
        for dx, dy, c in [(dx * edge, dy * edge, 0) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy] + [(0, 0, r | gr << 8 | b << 16)]: g.SetTextColor(dc, c); g.TextOutW(dc, x + dx, y + dy, t, len(t))
    first = ((d.away_name, o.NAME_COLOR, names, gap), (str(d.away_points), o.POINTS_COLOR, points, 2 * gap), (d.home_name, o.NAME_COLOR, names, gap), (str(d.home_points), o.POINTS_COLOR, points, 0))
    low = "    ".join(filter(None, (o.clock_text(d), d.down_text))); wide = sum(extent(f, t)[0] + s for t, _, f, s in first); below = extent(clock, low)[0]; width = max(wide, below + 2 * (row + gap)) + 2 * margin; x = (width - wide) // 2
    for t, c, f, s in first: write(x, line // 2, t, c, f); x += extent(f, t)[0] + s
    middle = (line + height) // 2 - edge; write((width - below) // 2, middle, low, o.NAME_COLOR, clock, ); g.GdiFlush()
    im = Image.fromarray(a[:, :width, 2::-1].copy()); K = 4; big = im.resize((im.width * K, im.height * K), Image.LANCZOS); p = ImageDraw.Draw(big)
    for x0, left in ((margin, d.away_timeouts), (width - margin - row, d.home_timeouts)):
        for n in range(o.TIMEOUTS): q = x0 + n * step; p.ellipse([v * K for v in (q, middle - size // 2, q + size, middle - size // 2 + size)], fill=o.POINTS_COLOR if n < left else o.USED_COLOR, outline=o.EDGE_COLOR, width=edge * K)
    return big.resize(im.size, Image.LANCZOS)
