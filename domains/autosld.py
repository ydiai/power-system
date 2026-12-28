"""依系統架構自動排版單線圖。

排版原則：每個支路獨占一個欄位，垂直線不重疊；跨匯流排的備援回路走目標匯流排上方的水平通道。
"""
from .cad import Drawing
from .netspec import Spec, ranks

COL, ROW, LEFT, TOP = 190, 360, 130, 250


def volt(b):
    v = f"{b.volt_v / 1000:g}kV" if b.volt_v >= 1000 else f"{b.volt_v:g}V"
    return f"DC {v}" if b.dc else v


def brk(c, x, y, spec, x_text=None, extra=()):
    kind, a, ka = spec
    c.rect(x - 7, y - 7, 14, 14)
    lines = [f"{kind} {a}A" + (f" {ka:g}kA" if ka else ""), *extra]
    c.texts(x + 11 if x_text is None else x_text, y, lines, 9)


def draw(s: Spec, res, date=""):
    bus = {b.id: b for b in s.buses}
    r = ranks(s)
    primary, cross, ties = {}, [], []
    for n, k in enumerate(s.links):
        if k.kind == "tie":
            ties.append(n)
    for i in bus:
        inc = [n for n, k in enumerate(s.links) if k.to == i and k.kind != "tie"]
        if inc:
            primary[i] = next((n for n in inc if not s.links[n].normally_open), inc[0])
            cross += [n for n in inc if n != primary[i]]
    kids = {i: [s.links[n].to for n in primary.values() if s.links[n].frm == i] for i in bus}

    def tie_order(ids):
        """有母聯的匯流排排在一起。"""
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
        """相鄰且有母聯的匯流排之間多留一欄，放母聯與標籤。"""
        return int(prev is not None and any({s.links[n].frm, s.links[n].to} == {prev, i} for n in ties))

    def span_of(ids):
        return sum(width[i] for i in ids) + sum(gap(a, b) for a, b in zip(ids, ids[1:]))

    def measure(i):
        for k in kids[i]:
            measure(k)
        width[i] = max(len(tops[i]), len(bots[i]) + span_of(tie_order(kids[i])), 2)
        return width[i]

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

    X = lambda c_: LEFT + c_ * COL + 30
    Y = {i: TOP + r[i] * ROW for i in bus}
    c = Drawing(LEFT + col * COL + 60, TOP + max(r.values()) * ROW + 330 + 18 * len(s.assumptions))
    span = {i: (X(start[i]) - 30, X(start[i] + width[i] - 1) + 30) for i in bus}
    topx = {(i, t): X(start[i] + j) for i in bus for j, t in enumerate(tops[i])}
    botx = {(i, t): X(start[i] + j) for i in bus for j, t in enumerate(bots[i])}

    for i, b in bus.items():
        x1, x2 = span[i]
        c.pwr((x1, Y[i]), (x2, Y[i]), width=4.5)
        info = f"{volt(b)}  {res['bus_a'][i]}A" + ("" if b.dc else f"  {res['ka'][i]:.1f}kA")
        c.text(x1 - 4, Y[i] - 8, b.name, 12, "end", bold=True)
        c.text(x1 - 4, Y[i] + 8, info, 9, "end")
        c.text(x1 - 4, Y[i] + 20, f"負載 {res['kva'][i]:.0f}{'kW' if b.dc else 'kVA'}" if res["kva"][i] else "備用", 9, "end")

    # 電源
    for n, x in enumerate(s.sources):
        if x.kind == "battery":
            continue
        i = x.bus
        px, y = topx[(i, ("src", n))], Y[i]
        if x.kind == "utility":
            c.pwr((px, y - 150), (px, y))
            c.line((px - 8, y - 138), (px, y - 150), (px + 8, y - 138))
            c.texts(px + 11, y - 140, [x.name, f"{volt(bus[i])} 受電"], 10)
            brk(c, px, y - 70, res["utils"][n])
        else:
            c.pwr((px, y - 108), (px, y))
            c.circle(px, y - 128, 20)
            c.text(px, y - 123, "G", 15, "middle", bold=True)
            c.texts(px + 25, y - 134, [x.name, f"{x.kva:g}kVA"], 10)
            brk(c, px, y - 70, res["gens"][n])

    def device(k, info, px, y1, y2):
        """在 y1(電源匯流排側) 到 y2 之間畫中間設備。"""
        my = y2 - 135
        if k.kind == "transformer":
            c.pwr((px, y1), (px, my - 24))
            c.circle(px, my - 10, 15, fill="none")
            c.circle(px, my + 10, 15, fill="none")
            c.pwr((px, my + 25), (px, y2))
            c.texts(px + 20, my - 12, [k.name or "TR", f"{info['kva']:g}kVA {info['z']:g}%Z",
                                       f"{volt(bus[k.frm])}/{volt(bus[k.to])}"], 9)
            brk(c, px, y2 - 50, info["sec"])
        elif k.kind in ("ups", "charger"):
            c.pwr((px, y1), (px, my - 22))
            c.rect(px - 24, my - 22, 48, 44)
            c.line((px - 24, my + 22), (px + 24, my - 22))
            c.text(px - 12, my - 6, "~", 14, "middle")
            c.text(px + 12, my + 17, "=" if k.kind == "charger" else "~", 14, "middle")
            c.pwr((px, my + 22), (px, y2))
            label = "UPS (內含電池)" if k.kind == "ups" else "充電器"
            c.texts(px + 29, my - 8, [k.name or label, f"{info['kva']:g}{'kW' if k.kind == 'charger' else 'kVA'}"], 9)
        else:
            c.pwr((px, y1), (px, y2))
            extra = [k.name] if k.name else []
            if info.get("cable"):
                extra.append(info["cable"])
            if k.kind == "ats":
                extra.append("ATS" + (" 備用" if k.normally_open else " 常用"))
            elif k.normally_open:
                extra.append("常開")
            c.texts(px + 9, my, extra, 9)

    for i, n in primary.items():
        k = s.links[n]
        px = topx[(i, ("in", n))]
        device(k, res["links"][n], px, Y[k.frm], Y[i])
        brk(c, px, Y[k.frm] + 32, res["links"][n]["pri"])
        c.dot(px, Y[k.frm])

    used = {}
    for n in cross:
        k = s.links[n]
        x1, x2 = botx[(k.frm, ("xout", n))], topx[(k.to, ("xin", n))]
        lane = used.get(r[k.to], 0)
        used[r[k.to]] = lane + 1
        ch = Y[k.to] - 80 + 13 * (lane % 4)
        if k.kind in ("feeder", "ats"):
            c.line((x1, Y[k.frm]), (x1, ch), (x2, ch), (x2, Y[k.to]), width=2)
            extra = [x for x in (k.name, res["links"][n].get("cable"),
                                 ("ATS 備用" if k.normally_open else "ATS 常用") if k.kind == "ats"
                                 else "常開" if k.normally_open else None) if x]
            c.texts(x1 + 9, Y[k.frm] + 75, extra, 9)
        else:   # 轉換設備畫在來源欄，再走通道
            device(k, res["links"][n], x1, Y[k.frm], min(ch, Y[k.frm] + 230))
            c.line((x1, min(ch, Y[k.frm] + 230)), (x1, ch), (x2, ch), (x2, Y[k.to]), width=2)
        brk(c, x1, Y[k.frm] + 32, res["links"][n]["pri"])
        c.dot(x1, Y[k.frm])
        c.dot(x2, Y[k.to])

    # 母聯
    for n in ties:
        k = s.links[n]
        a, b = sorted((k.frm, k.to), key=lambda i: span[i][0])
        gap1, gap2 = span[a][1], span[b][0]
        between = any(r[i] == r[a] and gap1 < span[i][0] < gap2 for i in bus)
        y = Y[a]
        label = [k.name or "母聯", "常開" if k.normally_open else "常閉"]
        if not between:
            mx = gap1 + (gap2 - gap1) * 0.3
            c.pwr((gap1, y), (gap2, y))
        else:
            mx, y = (gap1 + gap2) / 2, Y[a] + 240
            c.line((gap1, Y[a]), (gap1, y), (gap2, y), (gap2, Y[a]), width=2)
        kind, amp, ka = res["links"][n]["pri"]
        c.rect(mx - 7, y - 7, 14, 14)
        c.texts(mx, y - 30, [f"{kind} {amp}A"], 9, "middle")
        c.texts(mx, y + 20, label, 9, "middle")

    # 負載與電池
    for i in bus:
        y = Y[i]
        for kind, n in bots[i]:
            px = botx[(i, (kind, n))]
            if kind == "load":
                x, info = s.loads[n], res["loads"][n]
                c.dot(px, y)
                c.pwr((px, y), (px, y + 105), width=2)
                brk(c, px, y + 32, info["breaker"])
                c.text(px + 9, y + 70, info["cable"], 9)
                if x.kind == "motor":
                    c.circle(px, y + 120, 15)
                    c.text(px, y + 125, "M", 13, "middle", bold=True)
                elif x.kind in ("capacitor", "filter"):
                    if x.kind == "filter":
                        for j in range(3):
                            c.circle(px, y + 109 + j * 7, 4, fill="none")
                    c.line((px - 12, y + 128), (px + 12, y + 128), width=2)
                    c.line((px - 12, y + 135), (px + 12, y + 135), width=2)
                    c.line((px, y + 135), (px, y + 145))
                    c.line((px - 8, y + 145), (px + 8, y + 145))
                else:
                    c.poly([(px, y + 125), (px - 9, y + 105), (px + 9, y + 105)])
                unit = "kvar" if x.kind in ("capacitor", "filter") else "kW"
                c.texts(px, y + 160, [x.name, f"{x.kw:g}{unit}", f"{info['amps']:.0f}A"], 10, "middle")
            elif kind == "bat":
                x = s.sources[n]
                c.dot(px, y)
                c.pwr((px, y), (px, y + 100), width=2)
                c.rect(px - 5, y + 27, 10, 18)
                c.text(px + 10, y + 40, "Fuse", 9)
                for j in range(4):
                    w = 14 if j % 2 == 0 else 7
                    c.line((px - w, y + 100 + j * 8), (px + w, y + 100 + j * 8), width=2)
                c.texts(px, y + 150, [x.name, f"{x.ah:g}Ah"], 10, "middle")

    c.text(c.w / 2, 40, s.title, 24, "middle", bold=True)
    c.text(c.w - 20, 40, date, 11, "end")
    base = TOP + max(r.values()) * ROW + 260
    c.text(30, base, "假設事項與限制：", 12, bold=True)
    notes = s.assumptions + ["電纜僅按安培容量選定，未驗壓降；故障電流未計馬達與電纜阻抗。初步規劃用，不可直接施工。"]
    c.texts(30, base + 20, [f"{j}. {t}" for j, t in enumerate(notes, 1)], 10, step=17)
    return c
