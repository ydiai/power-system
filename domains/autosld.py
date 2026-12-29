"""依系統架構自動排版工程單線圖 (抽出式斷路器、CT/PT、保護電驛、NGR、盤框)。

排版原則：每個支路獨占一個欄位，垂直線不重疊；跨匯流排的備援回路走目標匯流排上方的水平通道。
保護與儀表配置是依電壓等級套用的典型組合 (見 drawing_rules.md)，未做保護協調。
"""
import math

from .cad import Drawing
from .netspec import Spec, amps, ct_ratio, ngr_ohm, ranks

COL, ROW, LEFT, TOP = 280, 580, 170, 440


def volt(b):
    v = f"{b.volt_v / 1000:g}kV" if b.volt_v >= 1000 else f"{b.volt_v:g}V"
    return f"DC {v}" if b.dc else v


def hv(b):
    return not b.dc and b.volt_v > 1000


class Pen(Drawing):
    """電力符號。座標為像素，(x, y) 是符號中心。"""

    def breaker(self, x, y, spec, b, label=True):
        kind, amp, ka = spec
        lv_case = "MCCB" in kind
        for dy, s in ((-24, 1), (24, -1)):                     # 抽出式接點
            for off in (0, 6):
                self.line((x - 7, y + dy + s * off), (x, y + dy + s * off - s * 7), (x + 7, y + dy + s * off))
        self.line((x, y - 24), (x, y - 11), width=2)
        self.line((x, y + 11), (x, y + 24), width=2)
        if hv(b):
            self.rect(x - 7, y - 11, 14, 22)
        else:
            self.circle(x, y - 10, 2.5)
            self.circle(x, y + 10, 2.5)
            self.line(*[(x + 9 * math.sin(math.pi * i / 10), y - 8 + 1.6 * i) for i in range(11)], width=1.5)
        if label:
            cls = ("24kV" if b.volt_v > 15000 else "12kV") if hv(b) else ("DC" if b.dc else "3P" if lv_case else "4P")
            self.texts(x - 14, y - 10, [kind.replace("DC ", ""), cls, f"{amp}A"] + ([f"{ka:g}kA"] if ka else []), 9, "end")

    def ct(self, x, y, text):
        self.line((x + 8, y - 9), (x, y - 6), (x + 8, y - 3), (x, y), (x + 8, y + 3), (x, y + 6), (x + 8, y + 9))
        self.texts(x - 10, y - 2, ["CT", text], 9, "end")

    def relay(self, x, y, title, codes):
        """電驛框左上角 (x, y)，回傳高度。"""
        h = 12 * len(codes) + 6
        self.rect(x, y, 52, h)
        for i, s in enumerate(codes):
            self.text(x + 26, y + 13 + 12 * i, s, 9, "middle")
        self.text(x + 54, y + 8, title, 9)
        return h

    def protect(self, x, cb_y, ct_y, title, codes, ct_text):
        """CT + 電驛 + 跳脫虛線。"""
        self.ct(x, ct_y, ct_text)
        top = ct_y - 20
        h = self.relay(x + 48, top, title, codes)
        self.line((x + 8, ct_y), (x + 48, ct_y))
        self.dash((x + 58, top + h if cb_y > top else top), (x + 58, cb_y), (x + 9, cb_y))
        self.poly([(x + 7, cb_y), (x + 15, cb_y - 4), (x + 15, cb_y + 4)])
        return top + h

    def ground(self, x, y):
        for j, w in enumerate((10, 6, 3)):
            self.line((x - w, y + j * 4), (x + w, y + j * 4))

    def ngr(self, x, y, ohm):
        """自中性點 (x, y) 向左引出接地；ohm=None 為直接接地。"""
        gx = x - 45
        self.line((x, y), (gx, y), (gx, y + 8))
        if ohm:
            self.rect(gx - 6, y + 8, 12, 26)
            self.line((gx, y + 34), (gx, y + 42))
            self.texts(gx - 10, y + 16, ["NGR 100A", f"{ohm:.1f} OHM"], 9, "end")
            self.ground(gx, y + 42)
        else:
            self.ground(gx, y + 8)

    def arrester(self, x, y):
        self.dot(x, y)
        self.line((x, y), (x + 26, y))
        self.rect(x + 26, y - 7, 22, 14)
        self.poly([(x + 44, y), (x + 34, y - 4), (x + 34, y + 4)])
        self.line((x + 48, y), (x + 58, y), (x + 58, y + 8))
        self.ground(x + 58, y + 8)
        self.text(x + 26, y - 11, "LA×3", 9)

    def pt(self, x, y, b):
        """自主回路 (x, y) 向右：熔絲 + PT。"""
        self.dot(x, y)
        self.line((x, y), (x + 22, y))
        self.rect(x + 22, y - 5, 18, 10)
        self.line((x + 22, y), (x + 52, y))
        for dx in (52, 66):
            self.line(*[(x + dx + (6 if i % 2 else 0), y - 10 + i * 4) for i in range(6)])
        self.line((x + 72, y), (x + 88, y))
        sec = "110/√3" if hv(b) else "110"
        pri = f"{b.volt_v / 1000:g}kV/√3" if hv(b) else f"{b.volt_v:g}V"
        self.texts(x + 90, y - 3, [f"PT×3 {pri}:{sec}V", "CL 0.5" + ("  PF 1A" if hv(b) else "  DF 2A")], 9)

    def transformer(self, x, y):
        for dy in (-8, 8):
            self.line(*[(x - 18 + i * 6, y + dy + (5 if i % 2 else -5)) for i in range(7)], width=1.6)
        self.line((x - 36, y - 6), (x - 28, y - 20), (x - 20, y - 6), (x - 36, y - 6))   # 一次 Δ
        for dx, dy in ((0, -9), (-8, 6), (8, 6)):                                          # 二次 Y
            self.line((x - 28, y + 16), (x - 28 + dx, y + 16 + dy))


def draw(s: Spec, res, date=""):
    bus = {b.id: b for b in s.buses}
    r = ranks(s)
    ties = [n for n, k in enumerate(s.links) if k.kind == "tie"]
    primary, cross = {}, []
    for i in bus:
        inc = [n for n, k in enumerate(s.links) if k.to == i and k.kind != "tie"]
        if inc:
            primary[i] = next((n for n in inc if not s.links[n].normally_open), inc[0])
            cross += [n for n in inc if n != primary[i]]
    kids = {i: [s.links[n].to for n in primary.values() if s.links[n].frm == i] for i in bus}

    def tie_order(ids):
        out = []
        for i in ids:
            if i in out:
                continue
            out.append(i)
            for n in ties:
                k = s.links[n]
                other = k.to if k.frm == i else k.frm if k.to == i else None
                if other in ids and other not in out:
                    out.append(other)
        return out

    tops = {i: ([("in", primary[i])] if i in primary else [])
               + [("src", n) for n, x in enumerate(s.sources) if x.bus == i and x.kind != "battery"]
               + [("xin", n) for n in cross if s.links[n].to == i] for i in bus}
    bots = {i: [("load", n) for n, x in enumerate(s.loads) if x.bus == i]
               + [("bat", n) for n, x in enumerate(s.sources) if x.bus == i and x.kind == "battery"]
               + [("xout", n) for n in cross if s.links[n].frm == i] for i in bus}
    width = {}

    def gap(prev, i):
        return int(prev is not None and any({s.links[n].frm, s.links[n].to} == {prev, i} for n in ties))

    def span_of(ids):
        return sum(width[i] for i in ids) + sum(gap(a, b) for a, b in zip(ids, ids[1:]))

    def measure(i):
        for k in kids[i]:
            measure(k)
        width[i] = max(len(tops[i]), len(bots[i]) + span_of(tie_order(kids[i])), 1)

    roots = tie_order([i for i in bus if i not in primary])
    for i in roots:
        measure(i)
    start = {}

    def place(i, col):
        start[i] = col
        col += len(bots[i])
        prev = None
        for k in tie_order(kids[i]):
            col += gap(prev, k)
            place(k, col)
            col += width[k]
            prev = k

    col, prev = 0, None
    for i in roots:
        col += gap(prev, i)
        place(i, col)
        col += width[i]
        prev = i

    def X(j):
        return LEFT + j * COL

    Y = {i: TOP + r[i] * ROW for i in bus}
    bottom = TOP + max(r.values()) * ROW + 370
    c = Pen(X(col) + 60, bottom + 80 + 18 * len(s.assumptions))
    span = {i: (X(start[i]) - 40, X(start[i] + width[i] - 1) + 40) for i in bus}
    topx = {(i, t): X(start[i] + j) for i in bus for j, t in enumerate(tops[i])}
    botx = {(i, t): X(start[i] + j) for i in bus for j, t in enumerate(bots[i])}

    # 匯流排與盤框
    for i, b in bus.items():
        x1, x2 = span[i]
        y = Y[i]
        c.pwr((x1, y), (x2, y), width=4.5)
        left, right = x1 - 105, x2 + 87
        top = y - (175 if i in primary else 170 if any(z.bus == i and z.kind != "battery" for z in s.sources) else 60)
        c.line((left, top), (right, top), (right, y + 285), (left, y + 285), (left, top), dash="chain")
        c.rect(left, top, max(80, 9 * len(b.name)), 18)
        c.text(left + 5, top + 13, b.name, 11, bold=True)
        system = f"DC {b.volt_v:g}V" if b.dc else (
            f"3ø3W {volt(b)}" if hv(b) else f"3ø4W {b.volt_v:g}/{round(b.volt_v / math.sqrt(3), -1):.0f}V")
        info = [system, f"{res['bus_a'][i]}A CU BUS"]
        if not b.dc:
            info.append(f"IC={res['ka'][i]:.1f}kA 1SEC")
        info.append(f"負載 {res['kva'][i]:.0f}{'kW' if b.dc else 'kVA'}" if res["kva"][i] else "備用")
        c.texts(left + 5, y - 48, info, 9, step=11)

    # 電源
    for n, x in enumerate(s.sources):
        if x.kind == "battery":
            continue
        b, px, y = bus[x.bus], topx[(x.bus, ("src", n))], Y[x.bus]
        i_fl = amps(x.kva or res["supply_kva"][x.bus], b)
        ratio = f"{ct_ratio(i_fl)}/5A"
        if x.kind == "utility":
            spec = res["utils"][n]
            c.pwr((px, y - 335), (px, y - 89))
            c.pwr((px, y - 41), (px, y))
            c.line((px - 8, y - 323), (px, y - 335), (px + 8, y - 323))
            c.texts(px + 12, y - 330, [x.name, f"{volt(b)} 受電"], 10)
            if hv(b):
                c.circle(px, y - 290, 3)                       # DS
                c.circle(px, y - 268, 3)
                c.rect(px - 4, y - 287, 8, 16, fill="#fff")
                c.line((px, y - 271), (px - 11, y - 290), width=1.5)
                c.text(px - 14, y - 276, "DS", 9, "end")
                c.arrester(px, y - 245)
                c.rect(px - 18, y - 228, 36, 20)               # MOF
                c.text(px, y - 214, "MOF", 9, "middle")
                c.dash((px + 18, y - 218), (px + 50, y - 218))
                c.rect(px + 50, y - 228, 44, 20)
                c.text(px + 72, y - 214, "METER", 9, "middle")
                c.text(px - 24, y - 214, "BY TPC", 9, "end")
                c.pt(px, y - 182, b)
            c.breaker(px, y - 65, spec, b)
            c.protect(px, y - 65, y - 135 if not hv(b) else y - 125,
                      "MFR", ["27/59", "50/51", "50N/51N", "86"] if hv(b) else ["LT/ST/GF"], ratio)
        else:
            c.pwr((px, y - 190), (px, y - 89))
            c.pwr((px, y - 41), (px, y))
            c.circle(px, y - 215, 25)
            c.text(px, y - 210, "G", 17, "middle", bold=True)
            c.line(*[(px - 12 + j * 2, y - 201 + 3 * math.sin(j * math.pi / 6)) for j in range(13)])
            c.texts(px + 32, y - 232, [x.name, f"{x.kva:g}kVA {volt(b)}"], 10)
            c.ngr(px - 25, y - 215, ngr_ohm(b))
            c.breaker(px, y - 65, res["gens"][n], b)
            codes = (["87G", "27/59", "81", "32", "40", "46", "51V", "86"] if x.kva >= 5000 else
                     ["27/59", "81", "32", "51V", "86"]) if hv(b) else ["27/59", "81", "32", "LT/ST/GF"]
            c.protect(px, y - 65, y - 140, "GPR", codes, ratio)

    def middle(k, n, info, px, y1, y2):
        """來源匯流排 (y1) 與下一級 (y2) 之間的轉換設備。"""
        my = y2 - 235
        if k.kind == "transformer":
            b2 = bus[k.to]
            c.pwr((px, y1), (px, my - 16))
            c.transformer(px, my)
            c.pwr((px, my + 16), (px, y2 - 129))
            dry = "乾式" if info["kva"] <= 10000 else "油浸"
            c.texts(px + 26, my - 14, [k.name or "TR", f"{volt(bus[k.frm])}-{volt(b2)}",
                                       f"{info['kva']:g}kVA Z={info['z']:g}%", f"NLTC ±2×2.5% {dry}"], 9)
            ohm = ngr_ohm(b2)
            if not b2.dc:
                c.ngr(px - 28, my + 16, ohm)
        else:
            c.pwr((px, y1), (px, my - 22))
            c.rect(px - 24, my - 22, 48, 44)
            c.line((px - 24, my + 22), (px + 24, my - 22))
            c.text(px - 12, my - 6, "~", 14, "middle")
            c.text(px + 12, my + 17, "=" if k.kind == "charger" else "~", 14, "middle")
            c.pwr((px, my + 22), (px, y2))
            label = "UPS (內含電池)" if k.kind == "ups" else "充電器"
            c.texts(px + 29, my - 8, [k.name or label, f"{info['kva']:g}{'kW' if k.kind == 'charger' else 'kVA'}"], 9)

    def outgoing(k, n, info, px, y):
        """來源匯流排下方的出線斷路器與保護。"""
        a = bus[k.frm]
        spec = info["pri"]
        c.dot(px, y)
        c.breaker(px, y + 48, spec, a)
        flow = info["kva"] if k.kind == "transformer" else res["kva"][k.to]
        if hv(a):
            codes = ["50/51", "50N/51N", "86"] + (["87T"] if k.kind == "transformer" and info["kva"] >= 5000 else [])
            c.protect(px, y + 48, y + 115, "MFR", codes, f"{ct_ratio(amps(max(flow, 1), a))}/5A")
        elif spec[0] == "ACB":
            c.protect(px, y + 48, y + 115, "", ["LT/ST/GF"], f"{ct_ratio(amps(max(flow, 1), a))}/5A")

    for i, n in primary.items():
        k = s.links[n]
        info, a, b = res["links"][n], bus[k.frm], bus[i]
        px, y1, y2 = topx[(i, ("in", n))], Y[k.frm], Y[i]
        c.pwr((px, y1), (px, y1 + 24))
        outgoing(k, n, info, px, y1)
        if k.kind == "transformer":
            c.pwr((px, y1 + 72), (px, y1 + 73))
            middle(k, n, info, px, y1 + 72, y2)
            c.breaker(px, y2 - 105, info["sec"], b)
            c.pwr((px, y2 - 81), (px, y2))
            i_sec = amps(info["kva"], b)
            codes = ["27/59", "50/51", "50N/51N", "86"] if hv(b) else ["LT/ST/GF"]
            c.protect(px, y2 - 105, y2 - 50, "MFR" if hv(b) else "", codes, f"{ct_ratio(i_sec)}/5A")
            c.pt(px, y2 - 150, b) if hv(b) else None
            c.dot(px, y2)
        elif k.kind in ("ups", "charger"):
            middle(k, n, info, px, y1 + 72, y2)
        else:
            c.pwr((px, y1 + 72), (px, y2))
            extra = [x for x in (k.name, info.get("cable"),
                                 ("ATS 備用" if k.normally_open else "ATS 常用") if k.kind == "ats"
                                 else "常開" if k.normally_open else None) if x]
            c.texts(px + 9, y2 - 110, extra, 9)
            c.dot(px, y2)

    used = {}
    for n in cross:
        k = s.links[n]
        info = res["links"][n]
        x1, x2 = botx[(k.frm, ("xout", n))], topx[(k.to, ("xin", n))]
        y1, y2 = Y[k.frm], Y[k.to]
        lane = used.get(r[k.to], 0)
        used[r[k.to]] = lane + 1
        ch = y2 - 38 + 9 * (lane % 4)
        c.pwr((x1, y1), (x1, y1 + 24))
        outgoing(k, n, info, x1, y1)
        if k.kind in ("feeder", "ats"):
            c.line((x1, y1 + 72), (x1, ch), (x2, ch), (x2, y2), width=2)
        else:
            end = min(ch, y1 + 345)
            middle(k, n, info, x1, y1 + 72, end + 190)
            c.line((x1, end), (x1, ch), (x2, ch), (x2, y2), width=2)
        extra = [x for x in (k.name, info.get("cable"),
                             ("ATS 備用" if k.normally_open else "ATS 常用") if k.kind == "ats"
                             else "常開" if k.normally_open else None) if x]
        c.texts(x1 + 9, y1 + 180, extra, 9)
        c.dot(x2, y2)

    # 母聯
    for n in ties:
        k = s.links[n]
        a, b = sorted((k.frm, k.to), key=lambda i: span[i][0])
        g1, g2, y0 = span[a][1], span[b][0], Y[a]
        between = any(r[i] == r[a] and g1 < span[i][0] < g2 for i in bus)
        y = y0 + 325 if between else y0
        mx = g1 + (g2 - g1) * 0.5
        if between:
            c.line((g1, y0), (g1, y), (g2, y), (g2, y0), width=2)
            c.pwr((mx - 26, y), (mx + 26, y), width=0.1)
        else:
            c.pwr((g1, y), (mx - 26, y))
            c.pwr((mx + 26, y), (g2, y))
        c.line((mx - 26, y), (mx - 11, y), width=2)
        c.line((mx + 11, y), (mx + 26, y), width=2)
        for x0, sgn in ((mx - 26, 1), (mx + 26, -1)):
            for off in (0, 6):
                c.line((x0 + sgn * off, y - 7), (x0 + sgn * (off + 7), y), (x0 + sgn * off, y + 7))
        c.rect(mx - 11, y - 7, 22, 14)
        kind, amp, ka = res["links"][n]["pri"]
        c.texts(mx, y - 26, [f"{kind} {amp}A" + (f" {ka:g}kA" if ka else "")], 9, "middle")
        c.texts(mx, y + 20, [(k.name or "母聯") + (" N.O." if k.normally_open else " N.C."), "與兩側進線互鎖"], 9, "middle")

    # 負載與電池
    for i, b in bus.items():
        y = Y[i]
        for kind, n in bots[i]:
            px = botx[(i, (kind, n))]
            c.dot(px, y)
            if kind == "load":
                x, info = s.loads[n], res["loads"][n]
                motor = x.kind == "motor"
                c.pwr((px, y), (px, y + 24), width=2)
                c.breaker(px, y + 48, info["breaker"], b)
                c.pwr((px, y + 72), (px, y + 192), width=2)
                i_fl = info["amps"]
                if hv(b):
                    codes = ["46/49", "50/51", "51G", "86"] if motor else ["50/51", "50N/51N", "86"]
                    c.protect(px, y + 48, y + 100, "MPR" if motor else "MFR", codes, f"{ct_ratio(i_fl)}/5A")
                    if motor:
                        c.circle(px, y + 140, 7, fill="none")
                        c.text(px - 12, y + 143, "ZCT 50/5A", 9, "end")
                elif info["breaker"][0] == "ACB":
                    c.protect(px, y + 48, y + 100, "", ["LT/ST/GF"], f"{ct_ratio(i_fl)}/5A")
                if x.starter:
                    c.rect(px - 16, y + 157, 32, 22)
                    c.text(px, y + 172, x.starter.upper(), 10, "middle")
                c.text(px + 8, y + 190, info["cable"], 9)
                if motor:
                    c.circle(px, y + 207, 15)
                    c.text(px, y + 212, "M", 13, "middle", bold=True)
                elif x.kind in ("capacitor", "filter"):
                    if x.kind == "filter":
                        for j in range(3):
                            c.circle(px, y + 196 + j * 7, 4, fill="none")
                    c.line((px - 12, y + 215), (px + 12, y + 215), width=2)
                    c.line((px - 12, y + 222), (px + 12, y + 222), width=2)
                    c.line((px, y + 222), (px, y + 228))
                    c.ground(px, y + 228)
                else:
                    c.poly([(px, y + 212), (px - 9, y + 192), (px + 9, y + 192)])
                unit = "kvar" if x.kind in ("capacitor", "filter") else "kW"
                c.texts(px, y + 247, [x.name, f"{x.kw:g}{unit}  {i_fl:.0f}A"], 10, "middle")
            elif kind == "bat":
                x = s.sources[n]
                c.pwr((px, y), (px, y + 100), width=2)
                c.rect(px - 5, y + 40, 10, 18)
                c.text(px + 10, y + 53, "Fuse", 9)
                for j in range(4):
                    w = 14 if j % 2 == 0 else 7
                    c.line((px - w, y + 100 + j * 8), (px + w, y + 100 + j * 8), width=2)
                c.texts(px, y + 150, [x.name, f"{x.ah:g}Ah"], 10, "middle")

    c.text(c.w / 2, 40, s.title, 26, "middle", bold=True)
    c.text(c.w - 20, 40, date, 11, "end")
    c.text(30, bottom + 20, "NOTE：", 12, bold=True)
    notes = s.assumptions + ["CT/PT、電驛代號、NGR 為依電壓等級套用的典型配置，未做保護協調；電纜未驗壓降；故障電流未計馬達與逆送。初步規劃用，不可直接施工。"]
    c.texts(30, bottom + 40, [f"{j}. {t}" for j, t in enumerate(notes, 1)], 10, step=17)
    return c
