"""工業/建築低壓配電設計：變壓器、電容器、幹線電纜、斷路器。"""
import math
from typing import List

from pydantic import BaseModel, Field

from .common import check, passed
from .tables import BREAKERS_AT, CABLES, DERATING, ICU_KA, TRANSFORMERS

KEY, TITLE = "distribution", "工業/建築配電"
V = 380.0


class Feeder(BaseModel):
    name: str
    cable_mm2: int = Field(description=f"每條導體截面積，限 {list(CABLES)}")
    runs: int = Field(description="每相並聯條數 1~4")
    breaker_at: int = Field(description=f"跳脫額定，限 {BREAKERS_AT}")


class Design(BaseModel):
    transformer_kva: int = Field(description=f"限 {list(TRANSFORMERS)}")
    capacitor_kvar: float
    main_icu_ka: int = Field(description=f"限 {ICU_KA}")
    feeders: List[Feeder]


def make_problem(rng):
    names = ["空壓機", "冰水主機", "生產線A", "生產線B", "照明插座", "泵浦"]
    loads = [{"name": n, "kw": rng.randrange(50, 221, 5), "pf": round(rng.uniform(0.72, 0.86), 2),
              "demand_factor": round(rng.uniform(0.65, 0.9), 2), "length_m": rng.randrange(30, 151, 5)}
             for n in rng.sample(names, rng.randint(3, 5))]
    return {
        "system": "22.8 kV / 380 V 三相，60 Hz", "loads": loads,
        "requirements": {
            "變壓器負載率_max_pct": 80, "改善後功因": "0.95~1.00 落後", "幹線壓降_max_pct": 3,
            "斷路器協調": "Ib <= 斷路器額定 <= 電纜降額後載流量",
            "電纜降額係數": DERATING, "主斷路器啟斷容量": "不小於匯流排三相短路電流(忽略電源阻抗)",
        },
        "cable_table_mm2_A_R_X": CABLES,
        "transformer_table_kVA_pctZ": {k: v[0] for k, v in TRANSFORMERS.items()},
    }


def _totals(p):
    P = sum(l["kw"] * l["demand_factor"] for l in p["loads"])
    Q = sum(l["kw"] * l["demand_factor"] * math.tan(math.acos(l["pf"])) for l in p["loads"])
    return P, Q


def evaluate(p, d: Design):
    checks, metrics = [], {}
    P, Q = _totals(p)
    Qn = Q - d.capacitor_kvar
    S = math.hypot(P, Qn)
    pf = P / S
    if d.transformer_kva not in TRANSFORMERS:
        return [check("變壓器容量為標準品", d.transformer_kva, False, str(list(TRANSFORMERS)), "改用標準容量")], {}
    z = TRANSFORMERS[d.transformer_kva][0] / 100
    ik = d.transformer_kva / (math.sqrt(3) * V * z)  # kA
    loading = S / d.transformer_kva * 100
    checks += [
        check("變壓器負載率 %", loading, loading <= 80, "<= 80", "加大變壓器或增加電容"),
        check("改善後功因", pf, pf >= 0.95 and Qn >= 0, "0.95~1.00 落後",
              "電容不足" if Qn >= 0 else "過補償成超前，減少電容"),
        check("主斷路器啟斷容量 kA", d.main_icu_ka, d.main_icu_ka in ICU_KA and d.main_icu_ka >= ik,
              f">= {ik:.1f}", "提高啟斷容量"),
    ]
    given = {f.name: f for f in d.feeders}
    for l in p["loads"]:
        n, f = l["name"], given.get(l["name"])
        if f is None or f.cable_mm2 not in CABLES or not 1 <= f.runs <= 4 or f.breaker_at not in BREAKERS_AT:
            checks.append(check(f"{n} 幹線資料完整且為標準品", 0, False, "名稱與題目一致、標準規格", "補齊或改用表列規格"))
            continue
        amp, r, x = CABLES[f.cable_mm2]
        ib = l["kw"] * l["demand_factor"] / (math.sqrt(3) * V / 1000 * l["pf"])
        iz = amp * f.runs * DERATING
        sinphi = math.sin(math.acos(l["pf"]))
        vd = math.sqrt(3) * ib * l["length_m"] / 1000 * (r * l["pf"] + x * sinphi) / f.runs / V * 100
        metrics[n] = {"Ib_A": round(ib, 1), "Iz_A": round(iz, 1), "In_A": f.breaker_at, "VD_pct": round(vd, 2)}
        checks += [
            check(f"{n} Ib<=In (A)", ib, ib <= f.breaker_at, f"<= {f.breaker_at}", "提高斷路器額定"),
            check(f"{n} In<=Iz (A)", f.breaker_at, f.breaker_at <= iz, f"<= {iz:.0f}", "加大電纜或並聯"),
            check(f"{n} 壓降 %", vd, vd <= 3, "<= 3", "加大電纜"),
        ]
    metrics.update(P_kW=round(P, 1), Q_before_kvar=round(Q, 1), S_after_kVA=round(S, 1), Ik_bus_kA=round(ik, 2))
    return checks, metrics


def baseline(p):
    P, Q = _totals(p)
    cap = math.ceil(max(0, Q - P * math.tan(math.acos(0.97))) / 10) * 10
    if Q - cap < 0:
        cap = math.floor(Q / 10) * 10
    S = math.hypot(P, Q - cap)
    kva = next(k for k in TRANSFORMERS if S / k <= 0.8)
    ik = kva / (math.sqrt(3) * V * TRANSFORMERS[kva][0] / 100)
    feeders = []
    for l in p["loads"]:
        options = [Feeder(name=l["name"], cable_mm2=s, runs=n, breaker_at=a)
                   for n in range(1, 5) for s in CABLES for a in BREAKERS_AT]
        options.sort(key=lambda f: (f.cable_mm2 * f.runs, f.breaker_at))
        for f in options:
            d = Design(transformer_kva=kva, capacitor_kvar=cap, main_icu_ka=100, feeders=[f])
            c, _ = evaluate({**p, "loads": [l]}, d)
            if passed(c[3:]):
                feeders.append(f)
                break
    return Design(transformer_kva=kva, capacitor_kvar=cap,
                  main_icu_ka=next(i for i in ICU_KA if i >= ik), feeders=feeders)


def diagram(p, d):
    lines = ["flowchart TD", f'  G["台電 22.8kV"] --> T["變壓器 {d.transformer_kva} kVA"]',
             f'  T --> B["380V 主匯流排 (Icu {d.main_icu_ka} kA)"]', f'  B --- C["電容器 {d.capacitor_kvar:g} kvar"]']
    for i, f in enumerate(d.feeders):
        lines.append(f'  B -->|"{f.breaker_at}AT, {f.runs}x{f.cable_mm2}mm2"| L{i}["{f.name}"]')
    return "\n".join(lines)
