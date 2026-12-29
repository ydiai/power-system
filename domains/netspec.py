"""指令模式的系統架構描述 (LLM 只填這份結構)、驗證與工程計算。"""
import math
from typing import Literal

from pydantic import BaseModel, Field

from .common import check
from .tables import BREAKERS_AT, CABLES, DERATING, ICU_KA


class Bus(BaseModel):
    id: str
    name: str = Field(description="匯流排/盤名，例如 22kV BUS-A、ADP、DDP")
    volt_v: float = Field(description="線電壓 V；直流為直流電壓")
    dc: bool = False


class Source(BaseModel):
    bus: str
    kind: Literal["utility", "generator", "battery"]
    name: str
    kva: float = Field(0, description="發電機 kVA")
    ah: float = Field(0, description="電池 Ah")
    fault_mva: float = Field(0, description="台電側短路容量 MVA，未知填 0")


class Link(BaseModel):
    frm: str = Field(description="電源側 bus id")
    to: str = Field(description="負載側 bus id")
    kind: Literal["transformer", "feeder", "tie", "ups", "charger", "ats"]
    name: str = ""
    kva: float = Field(0, description="變壓器/UPS/充電器容量，0=自動選定")
    pct_z: float = Field(0, description="變壓器 %Z，0=預設")
    normally_open: bool = False


class Load(BaseModel):
    bus: str
    kind: Literal["load", "motor", "capacitor", "filter"] = "load"
    name: str
    kw: float = Field(description="kW；電容器/濾波器填 kvar")
    pf: float = Field(0, description="0=預設")
    starter: Literal["", "vfd", "ms"] = Field("", description="馬達啟動方式：vfd 變頻器、ms 磁力開關、空白為直接出線")


class Spec(BaseModel):
    title: str
    buses: list[Bus]
    sources: list[Source]
    links: list[Link]
    loads: list[Load]
    assumptions: list[str] = Field(default_factory=list, description="指令沒講、由你假設的事項")


def validate(s: Spec) -> list[str]:
    err = []
    bus = {b.id: b for b in s.buses}
    if len(bus) != len(s.buses):
        err.append("bus id 重複")
    if not bus:
        return ["沒有任何匯流排"]
    for b in s.buses:
        if b.volt_v <= 0:
            err.append(f"{b.id} 電壓須大於 0")
    for x in [*s.sources, *s.loads]:
        if x.bus not in bus:
            err.append(f"{x.name} 指向不存在的 bus {x.bus}")
    for k in s.links:
        if k.frm not in bus or k.to not in bus or k.frm == k.to:
            err.append(f"link {k.name or k.kind} 的 bus 不存在或自連")
            continue
        a, b = bus[k.frm], bus[k.to]
        same = a.dc == b.dc and abs(a.volt_v - b.volt_v) < 1e-6
        if k.kind in ("tie", "feeder", "ats") and not same:
            err.append(f"{k.kind} {a.id}->{b.id} 兩端電壓/交直流必須相同")
        if k.kind == "transformer" and (a.dc or b.dc):
            err.append(f"變壓器 {a.id}->{b.id} 不可接直流")
        if k.kind == "charger" and (a.dc or not b.dc):
            err.append(f"充電器須由交流到直流 ({a.id}->{b.id})")
        if k.kind == "ups" and a.dc:
            err.append(f"UPS 輸入須為交流 ({a.id}->{b.id})")
    for x in s.sources:
        if x.bus in bus and x.kind == "battery" and not bus[x.bus].dc:
            err.append(f"電池 {x.name} 只能接直流匯流排")
        if x.kind == "generator" and x.kva <= 0:
            err.append(f"發電機 {x.name} 需填 kVA")
    if err:
        return err
    # 可達性與迴圈
    fed = {x.bus for x in s.sources}
    for _ in s.buses:
        for k in s.links:
            if k.frm in fed:
                fed.add(k.to)
            if k.kind == "tie" and k.to in fed:
                fed.add(k.frm)
    err += [f"{i} 沒有任何電源可到達" for i in bus if i not in fed]
    if ranks(s) is None:
        err.append("連接形成迴圈 (母聯請用 kind=tie)")
    return err


def ranks(s: Spec):
    """每個匯流排的層級 (電源在上)。有迴圈回傳 None。"""
    r = {b.id: 0 for b in s.buses}
    for _ in range(len(r) * 2 + 2):
        changed = False
        for k in s.links:
            if k.kind == "tie":
                top = max(r[k.frm], r[k.to])
                if r[k.frm] != top or r[k.to] != top:
                    r[k.frm] = r[k.to] = top
                    changed = True
            elif r[k.to] < r[k.frm] + 1:
                r[k.to] = r[k.frm] + 1
                changed = True
        if not changed:
            return r
    return None


# ---------------- 工程計算 ----------------
AT = sorted({15, 20, 30, 40, *BREAKERS_AT, 2500, 3200, 4000, 5000, 6300})
TR_STD = [50, 75, 100, 150, 200, 300, 500, 750, 1000, 1500, 2000, 2500, 3000, 5000, 7500, 10000,
          15000, 20000, 25000, 30000, 40000, 50000, 60000]
UPS_STD = [5, 10, 15, 20, 30, 40, 60, 80, 100, 160, 200, 300, 400, 500, 800]
HV_A = [630, 1250, 1600, 2000, 2500, 3150, 4000]
HV_KA = [12.5, 16, 20, 25, 31.5, 40, 50, 63]


CT_STD = [50, 75, 100, 150, 200, 300, 400, 500, 600, 800, 1000, 1200, 1500, 2000, 2500, 3000, 4000, 5000, 6000]
NGR_A = 100


def ct_ratio(i_load):
    return up(CT_STD, 1.25 * i_load)


def ngr_ohm(bus):
    """3~15kV 中性點電阻接地 (限流 100A)；其他電壓回傳 None。"""
    if bus.dc or not 1000 < bus.volt_v <= 15000:
        return None
    return bus.volt_v / math.sqrt(3) / NGR_A


def up(seq, x):
    return next((v for v in seq if v >= x - 1e-9), seq[-1])


def amps(kva, bus):
    return kva * 1000 / bus.volt_v if bus.dc else kva * 1000 / (math.sqrt(3) * bus.volt_v)


def load_kva(x: Load, dc):
    if x.kind in ("capacitor", "filter"):
        return 0
    return x.kw if dc else x.kw / (x.pf or (0.8 if x.kind == "motor" else 0.85))


def breaker(i_load, ka, bus):
    """回傳 (型式, 額定A, 啟斷kA)。"""
    hv = not bus.dc and bus.volt_v > 1000
    rating = up(HV_A if hv else AT, max(1.25 * i_load, 15))
    kind = ("GCB" if bus.volt_v >= 36000 else "VCB") if hv else ("ACB" if rating >= 800 else "MCCB")
    if bus.dc:
        return ("DC " + kind), rating, None
    return kind, rating, up(HV_KA if hv else ICU_KA, ka)


def design_amps(i_load, rating, bus):
    """電纜選定電流：低壓按保護額定；高壓由電驛保護，按負載電流 x 1.25。"""
    return 1.25 * i_load if not bus.dc and bus.volt_v > 1000 else rating


def cable(rating, bus):
    """按保護額定選 XLPE 銅導體 (僅安培容量，未驗壓降)。"""
    sizes = [k for k in CABLES if not (not bus.dc and bus.volt_v > 1000 and k < 38)]
    for n in range(1, 7):
        for mm2 in sizes:
            if n * CABLES[mm2][0] * DERATING >= rating:
                return f"{n}x{mm2}mm2" if n > 1 else f"{mm2}mm2"
    return "Bus Duct"


def analyze(s: Spec):
    """選定各元件額定並檢核。回傳 dict。"""
    bus = {b.id: b for b in s.buses}
    r = ranks(s)
    order = sorted(bus, key=r.get)
    kva = {i: sum(load_kva(x, bus[i].dc) for x in s.loads if x.bus == i) for i in bus}
    downstream = [k for k in s.links if k.kind != "tie"]
    for i in reversed(order):
        for k in downstream:
            if k.frm == i and not k.normally_open:
                kva[i] += kva[k.to] / (0.9 if k.kind in ("ups", "charger") else 1)

    checks, links, fault = [], {}, {}
    for i in order:
        cands, standby_mva = [], []
        for x in s.sources:
            if x.bus == i and x.kind == "utility":
                v = bus[i].volt_v
                cands.append(x.fault_mva or (10000 if v >= 100000 else 500 if v >= 3000 else 25))
            if x.bus == i and x.kind == "generator":
                cands.append(x.kva / 1000 / 0.15)
        for n, k in enumerate(s.links):
            if k.to != i or k.kind == "tie":
                continue
            up_mva = fault.get(k.frm, 0)
            label = k.name or f"{bus[k.frm].name}>{bus[k.to].name}"
            info = {}
            if k.kind == "transformer":
                size = k.kva or up(TR_STD, max(kva[i] * 1.25, 50))
                z = k.pct_z or (10 if size >= 10000 else 6)
                info = {"kva": size, "z": z}
                if up_mva:
                    (standby_mva if k.normally_open else cands).append(1 / (1 / up_mva + z / 100 / (size / 1000)))
                checks.append(check(f"{label} 負載率 %", 100 * kva[i] / size, kva[i] <= size, "<= 100", "加大變壓器"))
            elif k.kind in ("ups", "charger"):
                size = k.kva or up(UPS_STD, max(kva[i] * 1.25, 5))
                info = {"kva": size}
                checks.append(check(f"{label} 負載率 %", 100 * kva[i] / size, kva[i] <= size, "<= 100", "加大容量"))
                if not bus[i].dc:
                    cands.append(size / 1000 * 1.5)    # 靜態變流器限流約 1.5 倍
            elif up_mva:
                (standby_mva if k.normally_open else cands).append(up_mva)
            links[n] = info
        fault[i] = max([sum(cands), *standby_mva])
    # 母聯：單側電源停用時由另一側供全部
    for k in s.links:
        if k.kind == "tie":
            total = kva[k.frm] + kva[k.to]
            for n, t in enumerate(s.links):
                if t.kind == "transformer" and t.to in (k.frm, k.to):
                    checks.append(check(f"{t.name or t.to} 母聯投入 (N-1) 負載率 %", 100 * total / links[n]["kva"],
                                        total <= links[n]["kva"], "<= 100", "加大變壓器或卸載"))
    for x in s.sources:
        if x.kind == "generator":
            need = kva[x.bus]
            for k in downstream:                        # 備用投入的下游
                if k.frm == x.bus and k.normally_open:
                    need += kva[k.to]
            checks.append(check(f"{x.name} 容量 kVA (需求 {need:.0f})", x.kva, x.kva >= need, f">= {need:.0f}", "加大發電機或卸載"))
    ka = {i: (0 if bus[i].dc else fault[i] * 1000 / (math.sqrt(3) * bus[i].volt_v)) for i in bus}
    for i, v in ka.items():
        top = HV_KA[-1] if bus[i].volt_v > 1000 else ICU_KA[-1]
        if not bus[i].dc:
            checks.append(check(f"{bus[i].name} 故障電流 kA", v, v <= top, f"<= {top}", "加大 %Z 或分段"))

    for n, k in enumerate(s.links):
        a, b = bus[k.frm], bus[k.to]
        info = links.setdefault(n, {})
        flow = info.get("kva") if k.kind == "transformer" else kva[k.to] / (0.9 if k.kind in ("ups", "charger") else 1)
        if k.kind == "tie":
            flow = max([kva[k.frm], kva[k.to]] + [links[m]["kva"] for m, t in enumerate(s.links)
                                                if t.kind == "transformer" and t.to in (k.frm, k.to)])
        info["pri"] = breaker(amps(flow, a), max(ka[k.frm], ka[k.to] if k.kind == "tie" else 0), a)
        if k.kind == "transformer":
            info["sec"] = breaker(amps(flow, b), ka[k.to], b)
        if k.kind == "feeder":
            info["cable"] = cable(design_amps(amps(flow, a), info["pri"][1], a), a)
    loads = []
    for x in s.loads:
        b = bus[x.bus]
        q = x.kw if x.kind in ("capacitor", "filter") else load_kva(x, b.dc)
        i = amps(q, b)
        br = breaker(i * (1.2 if x.kind in ("capacitor", "filter") else 1), ka[x.bus], b)
        loads.append({"amps": i, "breaker": br, "cable": cable(design_amps(i, br[1], b), b)})
    gens = {n: breaker(amps(x.kva, bus[x.bus]), ka[x.bus], bus[x.bus]) for n, x in enumerate(s.sources)
            if x.kind == "generator"}
    supply = {i: max(kva[i], sum(links[n]["kva"] for n, k in enumerate(s.links)
                                 if k.frm == i and k.kind == "transformer"), 1) for i in bus}
    for k in s.links:                       # 母聯投入時單回受電供兩側
        if k.kind == "tie":
            supply[k.frm] = supply[k.to] = supply[k.frm] + supply[k.to]
    utils = {n: breaker(amps(supply[x.bus], bus[x.bus]), ka[x.bus], bus[x.bus])
             for n, x in enumerate(s.sources) if x.kind == "utility"}
    # 匯流排額定：涵蓋負載 (含備用投入) 與各進線斷路器額定
    bus_a = {}
    for i in bus:
        standby = sum(kva[k.to] for k in downstream if k.frm == i and k.normally_open)
        incoming = [links[n]["sec" if k.kind == "transformer" else "pri"][1]
                    for n, k in enumerate(s.links) if k.to == i and k.kind in ("transformer", "feeder", "ats")]
        incoming += [br[1] for n, br in [*gens.items(), *utils.items()] if s.sources[n].bus == i]
        hv = not bus[i].dc and bus[i].volt_v > 1000
        bus_a[i] = up(HV_A if hv else AT, max([amps(kva[i] + standby, bus[i]) * 1.25, 100, *incoming]))
    return {"kva": kva, "ka": ka, "bus_a": bus_a, "links": links, "loads": loads, "gens": gens, "utils": utils,
            "checks": checks, "supply_kva": supply}
