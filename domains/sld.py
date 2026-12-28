"""單線圖 (SVG)。不需額外套件；符號為簡化的常用畫法。"""
from xml.sax.saxutils import escape


class SLD:
    def __init__(self, width, height, title):
        self.w, self.h = width, height
        self.items = []
        self.text(width / 2, 28, title, size=18, anchor="middle", bold=True)

    def _add(self, s):
        self.items.append(s)

    def line(self, *pts, width=2):
        p = " ".join(f"{x:g},{y:g}" for x, y in pts)
        self._add(f'<polyline points="{p}" fill="none" stroke="#000" stroke-width="{width}"/>')

    def circle(self, x, y, r, fill="none"):
        self._add(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" stroke="#000" stroke-width="2"/>')

    def rect(self, x, y, w, h, fill="#fff"):
        self._add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}" stroke="#000" stroke-width="2"/>')

    def text(self, x, y, s, size=13, anchor="start", bold=False):
        weight = ' font-weight="bold"' if bold else ""
        self._add(f'<text x="{x:g}" y="{y:g}" font-size="{size}" text-anchor="{anchor}"{weight}>{escape(str(s))}</text>')

    def texts(self, x, y, lines, **kw):
        for i, s in enumerate(lines):
            self.text(x, y + i * 17, s, **kw)

    def bus(self, x1, x2, y, label=""):
        self.line((x1, y), (x2, y), width=6)
        if label:
            self.text(x1, y - 9, label, bold=True)

    def breaker(self, x, y):
        """斷路器：中心在 (x, y)，串接在導線上。"""
        self.rect(x - 8, y - 8, 16, 16)
        self.line((x - 8, y - 8), (x + 8, y + 8))
        self.line((x - 8, y + 8), (x + 8, y - 8))

    def grid(self, x, y):
        """電源：下緣端點在 (x, y+20)。"""
        self.rect(x - 20, y - 20, 40, 40)
        for d in range(-10, 30, 10):
            self.line((x - 20, y + d), (x + d, y - 20), width=1)

    def transformer(self, x, y):
        """雙繞組變壓器：上端 y-27，下端 y+27。"""
        self.circle(x, y - 10, 17)
        self.circle(x, y + 10, 17)

    def generator(self, x, y, label="G"):
        self.circle(x, y, 20, "#fff")
        self.text(x, y + 6, label, size=17, anchor="middle", bold=True)

    def load(self, x, y):
        """負載箭頭：由 (x, y) 向下。"""
        self.line((x, y), (x, y + 20))
        self._add(f'<polygon points="{x - 9},{y + 20} {x + 9},{y + 20} {x},{y + 36}" fill="#000"/>')

    def capacitor(self, x, y):
        """並聯電容：由 (x, y) 向下接地。"""
        self.line((x, y), (x, y + 18))
        self.line((x - 14, y + 18), (x + 14, y + 18), width=3)
        self.line((x - 14, y + 27), (x + 14, y + 27), width=3)
        self.line((x, y + 27), (x, y + 40))
        for i, half in enumerate((12, 8, 4)):
            self.line((x - half, y + 40 + i * 5), (x + half, y + 40 + i * 5))

    def converter(self, x, y):
        """DC/AC 變流器，中心 (x, y)，邊長 40。"""
        self.rect(x - 20, y - 20, 40, 40)
        self.line((x - 20, y + 20), (x + 20, y - 20), width=1)
        self.text(x - 9, y - 4, "~", size=16, anchor="middle")
        self.text(x + 9, y + 15, "=", size=15, anchor="middle")

    def pv(self, x, y):
        self.rect(x - 24, y - 17, 48, 34)
        for d in (-8, 8):
            self.line((x + d, y - 17), (x + d, y + 17), width=1)
        self.line((x - 24, y), (x + 24, y), width=1)

    def battery(self, x, y):
        for i in range(2):
            self.line((x - 16, y + i * 14), (x + 16, y + i * 14))
            self.line((x - 8, y + 7 + i * 14), (x + 8, y + 7 + i * 14), width=5)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w:g}" height="{self.h:g}" '
                f'viewBox="0 0 {self.w:g} {self.h:g}" font-family="Noto Sans CJK TC, Microsoft JhengHei, sans-serif">\n'
                f'<rect width="100%" height="100%" fill="#fff"/>\n' + "\n".join(self.items) + "\n</svg>\n")
