"""極簡繪圖層：同一份圖元輸出 SVG 與 DXF。座標原點在左上，y 向下。"""
from xml.sax.saxutils import escape


class Drawing:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.ops = []  # (種類, 圖層, 參數)

    # --- 基本圖元 ---
    def line(self, *pts, layer="SEC", width=1.0, dash=False):
        layer = {True: "DASH", "chain": "CHAIN"}.get(dash, layer)
        self.ops.append(("line", layer, (pts, width, dash)))

    def pwr(self, *pts, width=2.6):
        self.line(*pts, layer="POWER", width=width)

    def dash(self, *pts):
        self.line(*pts, dash=True)

    def circle(self, x, y, r, layer="SYM", fill="#fff"):
        self.ops.append(("circle", layer, (x, y, r, fill)))

    def dot(self, x, y, r=2.6):
        self.circle(x, y, r, fill="#000")

    def rect(self, x, y, w, h, layer="SYM", dash=False, fill="#fff"):
        if dash or fill == "none":
            self.line((x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y), layer=layer, dash=dash)
        else:
            self.ops.append(("rect", layer, (x, y, w, h, fill)))

    def poly(self, pts, layer="SYM"):
        self.ops.append(("poly", layer, (pts,)))

    def text(self, x, y, s, size=9, anchor="start", bold=False, rot=0):
        self.ops.append(("text", "TEXT", (x, y, str(s), size, anchor, bold, rot)))

    def texts(self, x, y, lines, size=9, anchor="start", step=None):
        for i, s in enumerate(lines):
            self.text(x, y + i * (step or size + 2), s, size, anchor)

    # --- 輸出 ---
    def svg(self):
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" font-family="Noto Sans CJK TC, Microsoft JhengHei, sans-serif">',
               '<rect width="100%" height="100%" fill="#fff"/>']
        for kind, _, a in self.ops:
            if kind == "line":
                pts, width, dash = a
                p = " ".join(f"{x:g},{y:g}" for x, y in pts)
                d = {True: ' stroke-dasharray="7,4"', "chain": ' stroke-dasharray="18,3,3,3,3,3"'}.get(dash, "")
                out.append(f'<polyline points="{p}" fill="none" stroke="#000" stroke-width="{width:g}"{d}/>')
            elif kind == "circle":
                x, y, r, fill = a
                out.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" stroke="#000" stroke-width="1"/>')
            elif kind == "rect":
                x, y, w, h, fill = a
                out.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}" stroke="#000"/>')
            elif kind == "poly":
                p = " ".join(f"{x:g},{y:g}" for x, y in a[0])
                out.append(f'<polygon points="{p}" fill="#000"/>')
            else:
                x, y, s, size, anchor, bold, rot = a
                if rot:
                    weight_rot = f' transform="rotate({-rot} {x:g} {y:g})"'
                else:
                    weight_rot = ""
                weight = ' font-weight="bold"' if bold else ""
                out.append(f'<text x="{x:g}" y="{y:g}" font-size="{size}" text-anchor="{anchor}"{weight}{weight_rot}>{escape(s)}</text>')
        return "\n".join(out + ["</svg>"]) + "\n"

    def save_dxf(self, path):
        import ezdxf
        from ezdxf.enums import TextEntityAlignment as A

        doc = ezdxf.new("R2010", setup=True)
        doc.styles.new("CJK", dxfattribs={"font": "msjh.ttc"})
        for name, color in (("POWER", 1), ("SEC", 7), ("DASH", 3), ("CHAIN", 4), ("SYM", 7), ("TEXT", 2)):
            doc.layers.add(name, color=color, linetype={"DASH": "DASHED", "CHAIN": "PHANTOM"}.get(name, "CONTINUOUS"),
                           lineweight=50 if name == "POWER" else 18)
        msp = doc.modelspace()
        f = lambda x, y: (x, self.h - y)
        for kind, layer, a in self.ops:
            attr = {"layer": layer}
            if kind == "line":
                msp.add_lwpolyline([f(*p) for p in a[0]], dxfattribs={**attr, "ltscale": 10} if a[2] else attr)
            elif kind == "circle":
                x, y, r, fill = a
                msp.add_circle(f(x, y), r, dxfattribs=attr)
                if fill == "#000":
                    hatch = msp.add_hatch(color=7, dxfattribs=attr)
                    hatch.paths.add_edge_path().add_arc(f(x, y), r)
            elif kind == "rect":
                x, y, w, h, _ = a
                msp.add_lwpolyline([f(x, y), f(x + w, y), f(x + w, y + h), f(x, y + h)], close=True, dxfattribs=attr)
            elif kind == "poly":
                pts = [f(*p) for p in a[0]]
                msp.add_lwpolyline(pts, close=True, dxfattribs=attr)
                msp.add_hatch(color=7, dxfattribs=attr).paths.add_polyline_path(pts, is_closed=True)
            else:
                x, y, s, size, anchor, _, rot = a
                align = {"start": A.LEFT, "middle": A.CENTER, "end": A.RIGHT}[anchor]
                msp.add_text(s, height=size * 0.75, dxfattribs={**attr, "style": "CJK", "rotation": rot}).set_placement(f(x, y), align=align)
        doc.saveas(path)
