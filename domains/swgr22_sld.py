"""22 kV 開關設備單線圖 (版面依使用者提供的範例圖描繪)。

座標：at(n) 選定第 n 張範例截圖，之後 (x, y) 即該截圖像素位置。
"""
from .cad import Drawing

K = 1.3
ORIGIN = {1: (-4, 80), 2: (0, 530), 3: (416, 498), 4: (407, 4)}


class P:
    def __init__(self, c):
        self.c, self.o = c, ORIGIN[2]

    def at(self, n):
        self.o = ORIGIN[n]
        return self

    def p(self, x, y):
        return (self.o[0] + x) * K, (self.o[1] + y) * K

    def L(self, *v, w=1.0, dash=False):
        self.c.line(*[self.p(v[i], v[i + 1]) for i in range(0, len(v), 2)], width=w, dash=dash,
                    layer="POWER" if w > 2 else "SEC")

    def H(self, *v):
        self.L(*v, w=3.6)

    def D(self, *v):
        self.L(*v, dash=True)

    def B(self, x1, y1, x2, y2):
        self.L(x1, y1, x2, y1, x2, y2, x1, y2, x1, y1, dash="chain")

    def R(self, x1, y1, x2, y2):
        x, y = self.p(x1, y1)
        self.c.rect(x, y, (x2 - x1) * K, (y2 - y1) * K)

    def O(self, x, y, r, fill="#fff"):
        self.c.circle(*self.p(x, y), r * K, fill=fill)

    def dot(self, x, y):
        self.O(x, y, 2.3, "#000")

    def T(self, x, y, s, h=10, a="start", rot=0):
        self.c.text(*self.p(x, y), s, round(h * K, 1), a, rot=rot)

    def Ts(self, x, y, lines, h=10, a="start", step=None):
        for i, s in enumerate(lines):
            self.T(x, y + i * (step or h + 1), s, h, a)

    def arrow(self, x, y, d="down", n=6):
        dx, dy = {"down": (0, 1), "up": (0, -1), "right": (1, 0), "left": (-1, 0)}[d]
        bx, by = x - dx * n, y - dy * n
        self.c.poly([self.p(x, y), self.p(bx - dy * n / 2, by + dx * n / 2), self.p(bx + dy * n / 2, by - dx * n / 2)])

    def box(self, cx, cy, lines, h=10, w=None, ht=None):
        w = w or max(len(s) for s in lines) * h * 0.62 + 6
        ht = ht or len(lines) * h + 4
        self.R(cx - w / 2, cy - ht / 2, cx + w / 2, cy + ht / 2)
        for i, s in enumerate(lines):
            self.T(cx, cy - ht / 2 + h * (i + 1), s, h, "middle")

    def relay(self, x, y, lines, r=13):
        self.O(x, y, r)
        h = 8.5
        for i, s in enumerate(lines):
            self.T(x, y + 3 + (i - (len(lines) - 1) / 2) * h, s, h, "middle")

    def ct(self, x, y, side=-1):
        """母線上的 CT 二次線圈。"""
        self.L(x, y - 9, x + 6 * side, y - 6, x, y - 3, x + 6 * side, y, x, y + 3, x + 6 * side, y + 6, x, y + 9)

    def ctt(self, x, y):
        for dx in (-7, 0, 7):
            self.O(x + dx, y, 2.3)

    def gnd(self, x, y):
        for i, h in enumerate((7, 4.5, 2)):
            self.L(x - h, y + i * 3, x + h, y + i * 3)

    def rl(self, x, y):
        """遠方/現場選擇。"""
        self.R(x - 10, y - 8, x + 10, y + 8)
        self.L(x - 10, y + 8, x + 10, y - 8)
        self.T(x - 4, y, "R", 8, "middle")
        self.T(x + 4, y + 7, "L", 8, "middle")

    def dses(self, x, y, label, lines, label_x=-16, label_y=-9):
        """DS/ES 三位置開關，(x, y) 為中心。"""
        self.O(x, y - 11, 2.3)
        self.O(x, y + 11, 2.3)
        self.L(x, y + 9, x + 8, y - 9, w=1.5)
        self.L(x - 6, y, x + 3, y)
        self.O(x - 12, y, 6)
        self.T(x - 12, y + 3.5, "M", 8.5, "middle")
        self.O(x + 14, y, 2.3)
        self.L(x + 16, y, x + 22, y)
        for dx, h in ((22, 8), (26, 6), (29, 3)):
            self.L(x + dx, y - h, x + dx, y + h)
        self.box(x + 29, y - 20, ["K"], 10, 14, 13)
        self.D(x + 22, y - 20, x + 10, y - 20, x + 5, y - 6)
        self.Ts(x + label_x, y + label_y, [label] + lines, 9, "end", 9.5)

    def vcb(self, x, y, lines, label_x=-17, dy=-13):
        self.R(x - 14, y - 7, x + 14, y + 7)
        self.Ts(x + label_x, y + dy, lines, 9, "end", 11)


# 各盤 (保護電驛框左緣-x, ER-框左緣, 上行虛線-框左緣, 電表中心-x)，量自原圖
BAY = {4: (59, 3, 19, 69), 5: (45, -15, 2, 50), 6: (54, 1, 21, 63),
       10: (28, 2, 18, 54), 11: (27, 3, 19, 36), 12: (72, 3, 19, 74)}


def feeder(q, d, n, x, kind):
    """饋線盤。kind: tr(一般變壓器) / bus(含匯流排PT) / hf(濾波器)。x 為全域座標。"""
    q.at(2)
    fa, ka = d["feeder_a"], d["ka"]
    ct = d["ct_hf"] if kind == "hf" else d["ct_tr"]
    bus_no = "1" if x < 1000 else "2"
    q.dot(x, 79)
    q.H(x, 79, x, 112)
    q.dses(x, 123, f"DS/ES-{n}", ["24kV", f"{fa}A"])
    q.H(x, 134, x, 155)
    q.vcb(x, 163, ["VCB", f"252-{n}", f"{fa}A", f"{ka}KA"], -19)
    q.rl(x - 34, 204)
    q.D(x - 24, 204, x - 7, 204, x - 7, 171)
    q.arrow(x - 7, 171, "up")
    q.H(x, 170, x, 658)
    # 電壓指示
    q.dot(x, 243)
    q.L(x, 243, x + 11, 243)
    q.L(x + 11, 236, x + 11, 250)
    q.L(x + 15, 236, x + 18, 243, x + 15, 250)
    q.O(x + 27, 243, 7)
    q.L(x + 22, 238, x + 32, 248)
    q.L(x + 22, 248, x + 32, 238)
    q.T(x + 35, 253, "3", 10)
    # 保護 CT 與 IED
    off, er_dx, up_dx, meter = BAY[n]
    bx = x + off
    er, up = bx + er_dx, bx + up_dx
    cy = 398 if kind == "hf" else 383
    q.ct(x, cy + (7 if kind == "hf" else 0))
    q.Ts(x - 14, 381 if kind != "hf" else 399, [f"{ct}/1A", "5P20"], 9.5, "end")
    q.T(x + 11, cy + 14, "3", 9.5)
    q.L(x, cy, bx, cy)
    q.ctt((x + bx) / 2 + 3, cy)
    q.T((x + bx) / 2 + 3, cy - 7, "CTT", 9, "middle")
    if kind == "hf":
        bottom = 412
        q.R(bx, 366, bx + 43, 376)
        q.R(bx, 376, bx + 43, bottom)
        for y, lab in ((374, f"286-{n}"), (387, "50/51"), (397, "50N/51N")):
            q.T(bx + 21.5, y, lab, 9, "middle")
        top = 366
    else:
        # 原圖 H12 標示 227-B1 (該盤位於 BUS-B)，照原圖描繪
        rows = [f"286-{n}", "50/51", "50N/51N", f"227-B{1 if n == 12 else bus_no}"]
        if kind == "bus":
            rows.append(f"251G-{bus_no}")
        for i, lab in enumerate(rows):
            q.R(bx, 362 + i * 10, bx + 43, 372 + i * 10)
            q.T(bx + 21.5, 370.5 + i * 10, lab, 9, "middle")
        bottom, top = 362 + len(rows) * 10, 362
    q.box(er, 330, ["ER"], 10, 18, 14)
    q.T(er, 319, "REM", 9.5, "middle")
    q.T(er - 9, 349, "LOC", 9.5, "middle")
    if er < bx:
        q.D(er, 337, er, 368, bx, 368)
        q.arrow(bx, 368, "right")
    else:
        q.D(er, 337, er, top)
        q.arrow(er, top)
    q.D(up, top, up, 91)
    q.arrow(up, 300, "up")
    q.dot(up, 91)
    q.D(up, 160, x + 15, 160)
    q.arrow(x + 15, 160, "left")
    q.D(up, 167, x + 15, 167)
    q.arrow(x + 15, 167, "left")
    q.D(bx + 19, bottom, bx + 19, bottom + 17)
    q.arrow(bx + 19, bottom + 17)
    q.T(bx + 23, bottom + 13, "IED", 9.5)
    q.box(bx + 19, bottom + 25, ["REM"], 10, 27, 14)
    # 計量
    q.ct(x, 462)
    q.Ts(x - 14, 461, [f"{ct}/1A", "0.5FS"], 9.5, "end")
    q.T(x + 11, 476, "3", 9.5)
    mx = x + meter
    q.L(x, 462, mx - 15, 462)
    q.ctt((x + mx - 15) / 2 + 2, 462)
    q.T((x + mx - 15) / 2 + 2, 455, "CTT", 9, "middle")
    q.box(mx, 462, ["MULTI", "METER"], 9, 31, 21)
    q.T(mx + 18, 457, "*NOTE4", 9.5)
    q.D(mx, 473, mx, 494)
    q.arrow(mx, 494)
    q.box(mx, 502, ["REM"], 10, 27, 14)
    q.T(mx, 519, "RS485", 10, "middle")
    # 匯流排差動 CT
    for y, bus_y in ((571, 597), (625, 652)):
        if x > 1000 and bus_y == 597:
            bus_y = 608            # 右半部 *F1 線位
        q.ct(x, y)
        q.Ts(x - 8, y - 4, ["1600/1A", "5P20"], 9, "end")
        q.L(x, y + 7, x + 23, y + 7, x + 23, bus_y)
        q.dot(x + 23, bus_y)
        q.T(x + 11, y + 20, "3", 9.5)
    q.L(x - 6, 658, x + 6, 658, x, 672, x - 6, 658)


def bpt(q, n, x, bx):
    """匯流排 PT 支路。x: 饋線 x, bx: PT x。"""
    q.at(2)
    q.dot(bx, 79)
    q.H(bx, 79, bx, 165)
    q.O(bx, 168, 2.3)
    q.O(bx, 188, 2.3)
    q.L(bx, 186, bx + 9, 170, w=1.5)
    q.L(bx + 13, 178, bx + 20, 178)
    for dx, h in ((24, 8), (28, 6), (31, 3)):
        q.L(bx + dx, 178 - h, bx + dx, 178 + h)
    q.T(bx - 13, 175, f"BPT D/ES-{n}", 9.5, "end")
    q.H(bx, 190, bx, 236)
    for y0 in (236, 253):
        q.L(bx - 8, y0, bx - 4, y0 + 11, bx, y0, bx + 4, y0 + 11, bx + 8, y0, w=1.3)
    q.T(bx + 13, 238, "3", 9.5)
    q.T(bx + 13, 269, "3", 9.5)
    q.T(bx + 13, 253, "BUS PT", 9.5)
    q.Ts(bx - 45, 259, ["22.8KV/120V", "√3         √3"], 9.5, "middle")
    q.L(bx - 70, 250, bx - 20, 250)
    for gx in (bx - 56, bx - 30):
        q.L(gx - 5, 236, gx, 242, gx + 5, 236)
        q.L(gx, 242, gx, 248, gx + 8, 248)
    q.L(bx - 50, 242, bx - 36, 242)
    q.L(bx, 264, bx, 283)
    q.L(bx, 283, bx + 6, 289, bx + 6, 297, bx, 303)
    q.Ts(bx + 13, 284, ["MCB", "3P2A"], 9.5)
    q.L(bx, 303, bx, 700)
    for y in (310, 318, 326):
        q.O(bx, y, 2.3)
    q.T(bx + 9, 321, "PTT", 9)
    q.dot(bx, 329)
    q.relay(bx - 26, 329, ["227CH", f"B{n}"], 13)
    q.D(bx - 39, 329, bx - 55, 329)
    q.arrow(bx - 55, 329, "left")
    q.box(bx - 68, 329, ["ANN"], 10, 27, 14)
    q.T(bx - 68, 317, "LOC", 9.5, "middle")
    q.T(bx - 68, 348, "REM", 9.5, "middle")
    for y in (393, 399, 463):
        q.dot(bx, y)
    n_bay = 5 if n == 1 else 11
    edge = x + BAY[n_bay][0] + 43
    q.L(edge, 393, bx, 393)
    q.L(edge, 399, bx + 28, 399)
    q.relay(bx + 42, 399, ["227", "X1"], 13)
    q.D(bx + 55, 399, bx + 74, 399, bx + 74, 91)
    q.arrow(bx + 63, 399, "right")
    q.dot(bx + 74, 91)
    q.L(x + BAY[n_bay][3] + 15, 463, bx, 463)
    q.L(bx, 700, bx + 18, 700)
    q.arrow(bx + 24, 700, "right")
    q.Ts(bx + 28, 704, [f"GCP-0{n}", "SYN. PNL"], 10)


def incomer(q, d, side):
    """主變二次側進線盤 H07 / H09 (座標取自第 1、4 張圖)。"""
    q.at(1)
    a, ka = d["incomer_a"], d["ka"]
    ct, rct = d["ct_in"], d["ct_87"]
    n, b = ("9", "2") if side else ("7", "1")
    X = 1489 if side else 516
    m = -1 if side else 1          # 鏡射方向
    mx = lambda v: X + m * (v - 516)  # 以左側座標表示
    q.H(X, 122, X, 426)
    q.L(X - 5, 124, X, 113, X + 5, 124, X - 5, 124)
    q.L(X - 8, 68, X, 55, X + 8, 68)
    q.L(X, 55, X, 113)
    q.L(X - 5, 80, X + 5, 80)
    q.T(X, 51, f"* {'G' if side else 'B'}", 11, "middle")
    q.T(X - 24 if side else X - 22, 22, "INCOMING", 10)
    q.Ts(X + 14 if side else X + 15, 83, ["POWER CABLE", f"{d['in_cable']}SQ.MM", "22kV"], 9.5)
    # OLTC 參考電壓
    ox = 1638 if side else 367
    q.L(ox - 8, 68, ox, 55, ox + 8, 68)
    q.L(ox, 55, ox, 152 if side else 135)
    q.L(ox - 5, 80, ox + 5, 80)
    q.T(ox, 51, f"*{'H' if side else 'A'}", 11, "middle")
    q.Ts(ox - 27 if side else ox - 23, 22, ["OLTC REF.", "VOLTAGE"], 10, "start", 12)
    q.Ts(ox + 15, 83, ["POWER CABLE", "4/C-5.5 SQ.MM", "600V"], 9.5)
    # 跳脫與差動
    tx = 1170 if side else 846
    q.L(tx - 8, 57, tx, 70, tx + 8, 57)
    q.T(tx, 51, f"*{'F' if side else 'C'}", 11, "middle")
    q.Ts(tx + 8 if side else tx - 27, 20, [f"386T-{b}", "TRIP"], 10)
    q.D(tx, 70, tx, 246, tx + (207 if side else -219), 246)
    q.arrow(tx + (207 if side else -219), 246, "right" if side else "left")
    dx = 1108 if side else 897
    q.L(dx - 8, 68, dx, 55, dx + 8, 68)
    q.L(dx, 55, dx, 322)
    q.L(dx - 5, 80, dx + 5, 80)
    q.T(dx, 51, f"*{'E' if side else 'D'}", 11, "middle")
    q.Ts(dx - 37 if side else dx - 18, 30, ["MAIN. TR", f"387T-{b} RELAY"], 10)
    q.Ts(dx - 89 if side else dx + 15, 83, ["POWER CABLE", "4/C-8 SQ.MM", "600V"], 9.5)
    q.L(dx, 322, X, 322)
    # 多功能電表
    bx = 1433 if side else 570
    q.box(bx, 152 if not side else 175, ["MULTI", "METER"], 9, 31, 21)
    my = 175 if side else 152
    q.L(X, my, bx - m * 15, my)
    q.ctt((bx + X) / 2, my)
    q.T((bx + X) / 2, my - 7, "CTT", 9, "middle")
    rx = 1348 if side else 653
    q.D(bx + m * 16, my, rx - m * 14, my)
    q.arrow(rx - m * 14, my, "left" if side else "right")
    q.box(rx, my + 2, ["REM"], 10, 27, 14)
    q.T(rx, my + 19, "RS485", 10, "middle")
    q.T(1383 if side else 588, my - 3, "NOTE4", 9.5)
    q.ct(X, my + 5, 1 if side else -1)
    q.Ts(1510 if side else 505, 187 if side else 155, [f"{ct}/1A", "0.5FS"], 9.5, "start" if side else "end")
    # PT 匯流線
    pv = 1297 if side else 708
    q.L(pv, 152 if side else 135, pv, 366)
    if side:
        q.L(1297, 152, 1638, 152)
        q.dot(1433, 152)
        q.L(1433, 152, 1433, 165)
    else:
        q.L(367, 135, 708, 135)
        q.dot(572, 135)
        q.L(572, 135, 572, 141)
    # 差動 CT 回路
    ys = (224, 254) if side else (195, 231)
    for i, y in enumerate(ys):
        q.ct(X, y, 1 if side else -1)
        q.Ts(1462 if side else 505, (214, 245)[i] if side else (190, 229)[i], [f"{ct}/1A", "5P20"], 9.5,
             "middle" if side else "end")
        q.T(X + (10 if side else 12), y + 14, "3", 9.5)
    if side:
        q.L(1489, 215, 1606, 215, 1606, 442, 1858, 442)
        q.L(1489, 245, 1593, 245, 1593, 452, 1858, 452)
    else:
        q.L(516, 186, 544, 186, 544, 178, 408, 178, 408, 442, 80, 442)
        q.L(516, 222, 544, 222, 544, 214, 422, 214, 422, 452, 94, 452)
    # IED
    ix = 1399 if side else 606
    rows = [f"286-{n}", f"227-B{b}", "50/51", "50N/51N"]
    for y1, y2 in ((240, 253), (253, 265), (265, 287)):
        q.R(ix - 21, y1, ix + 21, y2)
    q.T(ix, 250, rows[0], 9, "middle")
    q.T(ix, 262, rows[1], 9, "middle")
    q.T(ix, 274, rows[2], 9, "middle")
    q.T(ix, 284, rows[3], 9, "middle")
    q.box(ix, 219, ["ER"], 10, 18, 14)
    q.T(ix, 208, "REM", 9.5, "middle")
    q.T(ix - 13, 237, "LOC", 9.5, "middle")
    q.arrow(ix, 240)
    q.L(ix, 226, ix, 240)
    q.L(ix + m * 21, 258, pv, 258)
    q.dot(pv, 258)
    q.ct(X, 277, 1 if side else -1)
    q.Ts(1525 if side else 505, 286 if side else 272, [f"{ct}/1A", "5P20"], 9.5, "middle" if side else "end")
    q.L(X, 277, ix - m * 21, 277)
    q.ctt((X + ix) / 2 + m * 4, 277)
    q.T((X + ix) / 2, 269, "CTT", 9, "middle")
    q.D(ix, 287, ix, 305)
    q.arrow(ix, 305)
    q.T(1325 if side else 611, 297, "ABB REF620", 9.5)
    q.box(ix, 313, ["REM"], 10, 27, 14)
    q.ct(X, 322, 1 if side else -1)
    q.Ts(1510 if side else 505, 310, [f"{rct}/5A", "5P20", "25VA"], 9.5, "start" if side else "end")
    q.ctt(mx(548), 322)
    q.T(mx(548), 315, "CTT", 9, "middle")
    # 線路 PT
    q.dot(X, 366)
    q.H(X, 366, mx(535), 366)
    q.O(mx(537), 366, 2.3)
    q.O(mx(558), 366, 2.3)
    q.L(mx(539), 365, mx(557), 357, w=1.4)
    q.L(mx(547), 356, mx(547), 345)
    for k, h in enumerate((3, 6, 8)):
        q.L(mx(547) - h, 331 + k * 5, mx(547) + h, 331 + k * 5)
    q.H(mx(558), 366, mx(606), 366)
    for x0 in (605, 628):
        sgn = m if x0 == 605 else -m
        px = mx(x0 if x0 == 605 else x0)
        q.L(px, 354, px + sgn * 8, 360, px, 366, px + sgn * 8, 372, px, 378, w=1.3)
    q.T(mx(599), 377, "3", 9.5, "middle")
    q.T(mx(634), 377, "3", 9.5, "middle")
    q.L(mx(628), 366, mx(655), 366)
    q.L(mx(655), 366, mx(662), 359, mx(671), 359, mx(678), 366)
    q.Ts(mx(667), 340, ["MCB", "3P2A"], 9.5, "middle")
    q.L(mx(678), 366, pv, 366)
    for x0 in (686, 694, 702):
        q.O(mx(x0), 366, 2.3)
    q.T(mx(693), 379, "PTT", 9, "middle")
    q.dot(pv, 366)
    q.L(pv, 366, mx(725), 366)
    q.relay(mx(738), 366, ["227CH", f"-{n}"], 13)
    q.T(mx(757), 383, "3", 9.5, "middle")
    q.D(mx(751), 366, mx(774), 366)
    q.arrow(mx(774), 366, "left" if side else "right")
    q.box(mx(789), 366, ["ANN"], 10, 27, 14)
    q.T(mx(789), 354, "REM", 9.5, "middle")
    q.T(mx(789), 385, "LOC", 9.5, "middle")
    q.Ts(mx(603) if side else 617, 407, ["22.8KV/120V", "√3         √3"], 9.5, "middle")
    cx = mx(603) if side else 617
    q.L(cx - 32, 398, cx + 32, 398)
    for gx in (cx - 14, cx + 14):
        q.L(gx - 5, 381, gx, 387, gx + 5, 381)
        q.L(gx, 387, gx, 393, gx + 7, 393)
    q.L(cx - 9, 387, cx + 9, 387)
    q.T(1470 if side else 538, 378, "LPT", 9.5, "start" if not side else "end")
    q.Ts(1470 if side else 537, 388, [f"D/ES-{n}", "24kV"], 9, "end" if side else "start")
    # VCB、DS/ES
    q.vcb(X, 432, ["VCB", f"252-{n}", f"{a}A", f"{ka}KA"], 45 if side else -20, -42 if side else -16)
    q.rl(mx(486) if not side else 1459, 390 if not side else 410)
    if side:
        q.D(1469, 410, 1482, 410, 1482, 425)
    else:
        q.D(496, 390, 509, 390, 509, 425)
    q.arrow(1482 if side else 509, 425)
    q.D(ix - m * 21, 246, mx(569), 246, mx(569), 429, X + m * 15, 429)
    q.arrow(X + m * 15, 429, "right" if side else "left")
    q.H(X, 438, X, 452)
    q.dses(X, 463, f"DS/ES-{n}", [], -20, 3)
    q.H(X, 474, X, 529)
    ux = X + (-95 if side else 49)
    q.D(X + m * -15 if side else X + 15, 435, ux, 435, ux, 541)
    q.arrow(X - 15 if side else X + 15, 435, "right" if side else "left")
    q.dot(ux, 541)
    q.dot(X, 529)


def middle(q, d):
    """匯流排、母聯與匯流排差動。"""
    q.at(2)
    a, ka, ba = d["incomer_a"], d["ka"], d["bus_a"]
    q.H(51, 79, 985, 79)
    q.H(1062, 79, 1922, 79)
    q.T(58, 71, f"BUS-A 3ø 60Hz 24KV {ba}A {ka}KA (SYM.)", 12)
    q.T(1608, 75, f"BUS-B 3ø 60Hz 24KV {ba}A {ka}KA (SYM.)", 12)
    q.D(51, 91, 934, 91)
    q.D(1105, 91, 1922, 91)
    q.arrow(55, 91, "left", 8)
    q.arrow(1918, 91, "right", 8)
    q.T(24, 95, "*E4", 10)
    q.T(1930, 95, "*F4", 10)
    for y, lab in ((597, "1"), (652, "2")):
        q.arrow(55, y, "left", 8)
        q.arrow(1918, y, "right", 8)
        q.T(24, y + 4, f"*E{lab}", 10)
        q.T(1930, y + 4, f"*F{lab}", 10)
    q.L(51, 597, 1160, 597)
    q.L(884, 608, 1918, 608)
    q.L(51, 652, 1918, 652)
    q.L(89, 103, 89, 597)
    q.L(75, 103, 75, 652)
    q.dot(89, 597)
    q.dot(75, 652)
    q.L(1872, 103, 1872, 608)
    q.L(1886, 103, 1886, 652)
    # 母聯
    for x, n, lab_x in ((985, "81", -12), (1062, "82", -16)):
        q.dot(x, 79)
        q.H(x, 79, x, 133)
        q.dses(x, 144, f"DS/ES-{n}", [], lab_x)
    q.H(985, 155, 985, 358, 1062, 358, 1062, 155)
    q.vcb(983, 175, [], 0)
    q.Ts(1002, 190, ["VCB", "252-8", f"{a}A", f"{ka}KA"], 9, "middle", 9.5)
    q.rl(955, 214)
    q.D(965, 214, 978, 214, 978, 182)
    q.D(934, 91, 934, 453)
    q.D(1105, 91, 1105, 453)
    q.D(934, 175, 969, 175)
    q.arrow(969, 175, "right")
    q.D(1105, 175, 997, 175)
    q.arrow(997, 175, "left")
    q.dot(934, 175)
    q.dot(1105, 175)
    q.arrow(934, 440, "up")
    q.arrow(1105, 440, "up")
    q.ct(985, 257)
    q.Ts(978, 253, ["1600/1A", "5P20"], 9.5, "end")
    q.T(996, 272, "3", 9.5)
    q.L(985, 257, 1014, 257)
    q.ctt(998, 257)
    q.T(998, 250, "CTT", 9, "middle")
    for y1, y2, s in ((240, 252, "286-8"), (252, 262, "50/51"), (262, 274, "50N/51N")):
        q.R(1014, y1, 1057, y2)
        q.T(1035.5, y2 - 2, s, 9, "middle")
    q.box(1047, 208, ["ER"], 10, 18, 14)
    q.Ts(1047, 186, ["LOC", "REM"], 9.5, "middle")
    q.D(1047, 215, 1047, 240)
    q.arrow(1047, 240)
    q.D(1028, 240, 1028, 182, 997, 182)
    for x in (985, 1062):
        q.ct(x, 303, -1 if x == 985 else 1)
        q.T(x + (10 if x == 985 else -13), 323, "3", 9.5)
    q.Ts(975, 301, ["1600/1A", "5P20"], 9.5, "end")
    q.Ts(1052, 301, ["1600/1A", "5P20"], 9.5, "end")
    q.L(985, 300, 1006, 300, 1006, 293, 884, 293, 884, 608)
    q.L(1062, 299, 1160, 299, 1160, 597)
    for x, n in ((935, "B-1"), (1105, "B-2")):
        q.relay(x, 468, ["286", n], 15)
        q.D(x, 483, x, 508)
        q.arrow(x, 483, "up")
    q.D(950, 468, 1090, 468)
    q.arrow(950, 468, "left")
    q.arrow(1090, 468, "right")
    q.dot(1030, 468)
    q.D(1030, 468, 1030, 508)
    for cx, tag, ann_x, loc in ((949, "B-1", 930, 597), (1030, "CH", 1011, 652), (1119, "B-2", 1100, 608)):
        q.R(cx - 29, 508, cx + 28, 537)
        q.relay(cx - 14, 522, ["287", tag], 13)
        q.relay(cx + 13, 522, ["274", tag], 13)
        q.T(cx + 11, 550, "IED", 9.5)
        q.L(cx, 537, cx, loc)
        q.dot(cx, loc)
        q.D(ann_x, 537, ann_x, 553)
        q.arrow(ann_x, 553)
        q.box(ann_x, 560, ["ANN"], 10, 27, 14)
        q.Ts(ann_x, 576, ["REM", "LOC"], 9.5, "middle")
    # 盤框
    for x1, x2, name, nx in ((51, 350, "H04", 325), (350, 666, "H05", 642), (666, 875, "H06", 854),
                             (875, 1170, "H08", 1146), (1170, 1338, "H10", 1313), (1338, 1679, "H11", 1655),
                             (1679, 1922, "H12", 1898)):
        q.B(x1, 32, x2, 673)
        q.box(nx, 43, [name], 14, 46, 22)
    for x in (51, 1922):
        q.L(x, 673, x, 716, dash="chain")
    q.at(1)
    for x1, x2, name, nx in ((229, 1022, "H07", 253), (1022, 1796, "H09", 1771)):
        q.B(x1, 113, x2, 483)
        q.box(nx, 125, [name], 14, 46, 22)
    q.T(229, 106, "BSS1 22KV SWGR", 11)
    q.at(2)
    q.T(17, 370, "FOR CONT. SEE DWG. NO.", 11.5, "middle", rot=90)
    q.T(35, 370, d["dwg_cont"], 11.5, "middle", rot=90)
    q.T(1953, 370, "FOR CONT. SEE DWG. NO.", 11.5, "middle", rot=90)
    q.T(1971, 370, d["dwg_cont"], 11.5, "middle", rot=90)
    q.L(51, 240, 51, 280, 62, 292, 40, 305, 51, 318, 51, 360)
    q.at(4)
    for cx, x1, x2 in ((228, -20, 525), (973, 698, 1211)):
        q.Ts(cx, 24, ["FOR CONT.SEE DWG. NO", d["prev_dwg"]], 13, "middle", 20)
        q.L(x1, 69, x1 + 6, 63, cx - 5, 63, cx, 56, cx + 5, 63, x2 - 6, 63, x2, 69)


def step_down(q, x, name, kva, z, mva_label, lv_ct=False, aux=False):
    """22kV-380/220V 變壓器。x 為全域座標。"""
    q.at(2)
    q.L(x, 672, x, 741)
    q.L(x - 5, 692, x + 5, 692)
    q.Ts(x + 9, 694, ["POWER CABLE", "3-1/C-120 SQ.MM", "22kV"], 9.5)
    q.L(x - 5, 741, x, 731, x + 5, 741, x - 5, 741)
    v = 0 if aux else 28           # 發電機側變壓器繞組位置較低
    q.H(x, 741, x, 750 + v)
    for y in (752 + v, 784 + v):
        q.L(x - 14, y, x - 7, y + 12, x, y, x + 7, y + 12, x + 14, y, w=2.2)
    q.H(x, 764 + v, x, 784 + v)
    q.H(x, 796 + v, x, 862 if not aux else 872)
    q.L(x + 19, 761 + v, x + 25, 750 + v, x + 31, 761 + v, x + 19, 761 + v)
    nx = x + 40
    q.L(x + 14, 790 + v, x + 20, 790 + v)
    q.L(x + 20, 778 + v, x + 27, 787 + v, x + 34, 778 + v)
    q.L(x + 27, 787 + v, x + 27, 795 + v, nx, 795 + v, nx, 835 + v)
    q.ct(nx, 812 + v)
    q.gnd(nx, 835 + v)
    q.Ts(x + 7, 815 + v, ["600/1A", "5P20", "5VA"], 9, "start")


def loads(q, p, d):
    """變壓器、濾波器等出線設備。"""
    kv = lambda k: [f"22KV-380/220V", f"{k}/{round(k * 1.33) if k >= 1000 else round(k * 4 / 3)}KVA", "(AN/AF)", f"Z={p['pct_z']}%(@AN)"]
    g, s = p["kva_gen"], p["kva_aux"]
    # LTGA / LTGB
    for n, x, bx1, bx2, tag, dg in (("A", 155, 55, 250, "BSS1-LTGA", "1"), ("B", 1750, 1676, 1860, "BSS1-LTGB", "2")):
        step_down(q, x, tag, g, p["pct_z"], "")
        q.L(x + 40, 840, x + 60, 840, x + 60, 912)
        q.arrow(x + 60, 912)
        q.L(x, 862, x, 912)
        q.arrow(x, 912)
        q.L(x - 8, 881, x + 6, 881)
        q.T(x - 10, 884, "BUS DUCT", 9.5, "end")
        q.B(bx1, 722, bx2, 871)
        q.B(bx1, 722, bx1 + 60, 763)
        q.Ts(bx1 + 5, 737, ["BSS1-", f"LTG{n}"], 14, "start", 17)
        q.Ts(x + 9, 737, [tag] + kv(g), 9)
        q.Ts(x + (40 if n == "A" else 10), 924, ["TO DIESEL GENERATOR EDG" + dg, "FOR CONT. SEE DWG. NO.",
                                                  d["dg_dwg"][int(dg) - 1]], 9.5, "middle", 10)
    q.dot(96, 871)
    q.L(96, 871, 96, 945)
    q.gnd(96, 945)
    q.L(90, 921, 102, 921)
    q.T(84, 925, "1/C-100mm²x2", 9.5, "end")
    # LTA / LTB
    for n, x, bx1, bx2, gx in (("A", 436, 342, 601, 654), ("B", 1409, 1315, 1574, 1627)):
        b = "1" if n == "A" else "2"
        step_down(q, x, f"BSS1-LT{n}", s, p["pct_z"], "", aux=True)
        edge = x + BAY[5 if n == "A" else 11][0] + 43
        q.L(x + 40, 812, x + 93, 812, x + 93, 407, edge, 407)
        q.B(bx1, 722, bx2, 874)
        q.B(bx1, 722, bx1 + 62, 763)
        q.Ts(bx1 + 5, 737, ["BSS1-", f"LT{n}"], 14, "start", 17)
        q.Ts(x - 90, 778, [f"BSS1-LT{n}"] + kv(s), 9)
        q.dot(x, 823)
        q.H(x, 823, x - 26, 823)
        q.L(x - 26, 823, x - 33, 817, x - 46, 817, x - 53, 823)
        q.O(x - 26, 823, 2.3)
        q.O(x - 53, 823, 2.3)
        q.Ts(x - 37, 836, ["MCB", "400AF", "300AT", "50kA"], 9, "middle", 10)
        q.T(x - 63, 846, "4P", 9, "middle")
        q.L(x - 53, 823, x - 80, 823)
        q.L(x - 92, 823, x - 80, 817, x - 80, 829, x - 92, 823)
        q.L(x - 92, 823, x - 108, 823, x - 108, 938)
        q.arrow(x - 108, 938)
        q.dot(x, 828)
        q.L(x, 828, x + 67, 828, x + 67, 836)
        q.ct(x, 845, 1)
        q.L(x, 845, x + 52, 845)
        q.box(x + 67, 845, ["MULTI", "METER"], 9, 31, 21)
        q.D(x + 83, 845, x + 101, 845)
        q.arrow(x + 101, 845, "right")
        q.box(x + 115, 845, ["REM"], 10, 27, 14)
        q.T(x + 115, 862, "RS485", 10, "middle")
        q.Ts(x + 9, 855, ["1000/1A", "0.3B-0.9"], 9)
        q.L(x - 5, 866, x, 874, x + 5, 866, x - 5, 866)
        q.L(x, 874, x, 936)
        q.L(x - 8, 878, x - 8, 920, x - 4, 926)
        q.L(x + 8, 878, x + 8, 920, x + 4, 926)
        q.L(x - 8, 895, x + 8, 895)
        q.T(x + 34, 898, "BUS DUCT", 9.5)
        q.arrow(x, 936)
        q.Ts(x, 949, ["TO 380V SWGR", "(N.I.C.)"], 9.5, "middle")
        for i, lab in enumerate(("WH", "WL")):
            q.relay(x + 103, 797 + i * 27, ["249", lab], 12)
        q.D(x + 103, 785, x + 103, 369, edge, 369)
        q.arrow(edge, 369, "left")
        q.dot(bx2, 815)
        q.L(bx2, 815, gx, 815, gx, 853)
        q.gnd(gx, 853)
        q.L(gx - 28, 809, gx - 28, 821)
        q.T(gx - 26, 797, "1/C-100mm²x2", 9.5, "middle")
        q.L(x - 115, 884, x - 100, 884)
        q.Ts(x - 93, 882, ["LTA-ADPM-P", "4-1/C-150 SQ.MM", "600V"], 9)
        q.Ts(x - 108, 948, ["TO ADPM", "FOR CONT. SEE DWG. NO.", d["adp_dwg"]], 9.5, "middle", 9.5)
    # 諧波濾波器
    for n, x, cx, bx1, bx2 in (("1", 743, 924, 851, 1010), ("2", 1228, 1135, 1063, 1221)):
        q.L(x, 672, x, 692, cx, 692, cx, 737)
        q.L(cx - 5, 701, cx + 5, 701)
        q.Ts(cx + 14, 702, ["POWER CABLE", "3-1/C-120 SQ.MM", "22kV"], 9.5)
        q.L(cx - 5, 737, cx, 726, cx + 5, 737, cx - 5, 737)
        q.B(bx1, 725, bx2, 888)
        q.B(bx1, 725, bx1 + 62, 766)
        q.Ts(bx1 + 5, 740, ["BSS1-", f"HF{n}"], 14, "start", 17)
        for i, dx in enumerate((-15, 0, 15)):
            q.L(cx, 737, cx + dx, 764, cx + dx, 771)
            for k in range(4):
                q.O(cx + dx, 774 + k * 5, 2.8, "none")
            q.R(cx + dx + 4, 772, cx + dx + 8, 791)
            q.L(cx + dx, 792, cx + dx, 809)
        q.T(cx - 70, 807, "Capacitor Bank", 8)
        q.L(cx - 50, 809, cx + 50, 809)
        for dx in (-50, 50):
            q.L(cx + dx, 809, cx + dx, 820)
            q.L(cx + dx - 6, 820, cx + dx + 6, 820)
            q.L(cx + dx - 6, 824, cx + dx + 6, 824)
            q.L(cx + dx, 824, cx + dx, 834)
            for tx in (-28, 28):
                q.L(cx + dx, 834, cx + dx + tx, 855)
                mxp, myp = cx + dx + tx / 2, 844.5
                q.L(mxp - 5, myp + 3 * (1 if tx > 0 else -1), mxp + 1, myp - 5 * (1 if tx > 0 else -1))
                q.L(mxp - 1, myp + 5 * (1 if tx > 0 else -1), mxp + 5, myp - 3 * (1 if tx > 0 else -1))
        q.L(cx - 78, 855, cx + 78, 855)
        q.Ts(cx, 824, ["UCT 10-20A/5A", "15VA CL.1.0"], 8, "middle", 8)
        q.ct(cx, 842, 1)
        # 不平衡保護回 IED
        for off in (0, 7):
            if n == "1":
                q.L(cx - 8 + off, 855, cx - 8 + off, 873, 822 + off, 873, 822 + off, 570 + off,
                    863 - off, 570 + off - 0, 863 - off, 392 + off, 840, 392 + off)
            else:
                q.L(cx + 8 - off, 855, cx + 8 - off, 873, 1279 + off, 873, 1279 + off, 563 + off,
                    1326 - off, 563 + off, 1326 - off, 392 + off, 1299, 392 + off)
        q.L(cx, 888, cx, 960)
        q.dot(cx, 888)
        q.L(cx - 6, 939, cx + 6, 939)
        q.gnd(cx, 960)
        q.T(cx - 10, 943, "1/C-30mm²x2", 9.5, "end")
        q.Ts(bx1 + 46, 899, ["HARMONIC", "FILTER"], 9.5, "middle")
        q.Ts(cx + 41, 899, [f"R={p['hf_r']}", f"L={p['hf_l_mh']}(mH)", f"C={p['hf_c_uf']}(uF)"], 9.5)
    q.T(926, 995, p["title"], 26, "middle")


def draw(p, d):
    c = Drawing(int(1995 * K), int(1540 * K))
    q = P(c)
    middle(q, d)
    incomer(q, d, 0)
    incomer(q, d, 1)
    for n, x, kind in ((4, 155, "tr"), (5, 436, "bus"), (6, 743, "hf"), (10, 1228, "hf"), (11, 1409, "bus"),
                       (12, 1750, "tr")):
        feeder(q, d, n, x, kind)
    bpt(q, 1, 436, 582)
    bpt(q, 2, 1409, 1583)
    q.at(2)
    q.box(1419, 196, ["K"], 10, 14, 13)
    q.D(1419, 170, 1419, 189)
    loads(q, p, d)
    return c
