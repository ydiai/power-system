"""69 kV 環路電力潮流、N-1 分析與單機無限匯流排暫態穩定。"""
import math
from typing import List

import pandapower as pp
from pydantic import BaseModel, Field

from .common import check, passed

KEY, TITLE = "loadflow", "電力潮流與穩定度"
CONDUCTORS = {  # 名稱: (R, X ohm/km, C nF/km, 熱容量 kA)
    "ACSR_240": (0.125, 0.40, 9.0, 0.60), "ACSR_410": (0.074, 0.39, 9.3, 0.84),
    "ACSR_2x240": (0.063, 0.31, 11.5, 1.20), "ACSR_2x410": (0.037, 0.30, 12.0, 1.68),
}
LINES = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)]
BREAKER_CYCLES = [3, 5, 8]


class Design(BaseModel):
    conductors: List[str] = Field(description=f"依題目 lines 順序共 5 條，限 {list(CONDUCTORS)}")
    capacitor_mvar: List[float] = Field(description="BUS1~BUS4 並聯電容 Mvar，共 4 個")
    slack_vm_pu: float = Field(description="0.98~1.05")
    gen_vm_pu: float = Field(description="BUS2 發電機端電壓 0.98~1.05")
    breaker_cycles: int = Field(description=f"故障清除時間(週波)，限 {BREAKER_CYCLES}")


def make_problem(rng):
    return {
        "system": "69 kV，60 Hz；BUS0 為平衡匯流排(主變電所)，BUS2 接發電機",
        "lines": [{"from": a, "to": b, "km": rng.randrange(6, 21)} for a, b in LINES],
        "loads": [{"bus": i, "mw": rng.randrange(12, 29), "mvar": rng.randrange(6, 17)} for i in range(1, 5)],
        "gen_mw": rng.randrange(20, 41, 5),
        "stability": {"說明": "發電機經升壓變壓器及雙回線接無限匯流排；一回線首端三相故障，清除時切除該回",
                      "H_s": round(rng.uniform(3.0, 5.0), 1), "E_pu": 1.15, "Vinf_pu": 1.0,
                      "Xd_transient_pu": 0.25, "Xt_pu": 0.10, "X_each_line_pu": round(rng.uniform(0.35, 0.55), 2),
                      "Pm_pu": round(rng.uniform(0.75, 0.95), 2)},
        "conductor_table_R_X_C_kA": CONDUCTORS,
        "requirements": {"正常電壓_pu": "0.95~1.05", "正常線路負載_max_pct": 80,
                         "N-1電壓_pu": "0.92~1.05", "N-1線路負載_max_pct": 100, "清除時間": "<= CCT/1.2"},
    }


def build(p, d):
    net = pp.create_empty_network(f_hz=60)
    buses = [pp.create_bus(net, 69) for _ in range(5)]
    pp.create_ext_grid(net, buses[0], vm_pu=d.slack_vm_pu)
    pp.create_gen(net, buses[2], p_mw=p["gen_mw"], vm_pu=d.gen_vm_pu, min_q_mvar=-20, max_q_mvar=30)
    for ln, name in zip(p["lines"], d.conductors):
        r, x, c, ka = CONDUCTORS[name]
        pp.create_line_from_parameters(net, ln["from"], ln["to"], ln["km"], r, x, c, ka)
    for l in p["loads"]:
        pp.create_load(net, l["bus"], l["mw"], l["mvar"])
    for i, q in enumerate(d.capacitor_mvar, 1):
        if q > 0:
            pp.create_shunt(net, buses[i], q_mvar=-q)
    return net


def solve(net):
    pp.runpp(net, enforce_q_lims=True)
    return (float(net.res_bus.vm_pu.min()), float(net.res_bus.vm_pu.max()),
            float(net.res_line.loading_percent.max()), float(net.res_line.pl_mw.sum()))


def critical_clearing_time(s):
    """RK4 積分 swing equation，以二分法找 CCT (s)。"""
    x0, xl = s["Xd_transient_pu"] + s["Xt_pu"], s["X_each_line_pu"]
    pre = s["E_pu"] * s["Vinf_pu"] / (x0 + xl / 2)
    post = s["E_pu"] * s["Vinf_pu"] / (x0 + xl)
    pm, ws = s["Pm_pu"], 2 * math.pi * 60
    if pm >= post:
        return 0.0
    d0 = math.asin(pm / pre)
    dmax = math.pi - math.asin(pm / post)

    def stable(tc):
        delta, w, t, h = d0, 0.0, 0.0, 0.001
        while t < 3.0:
            pmax = 0.0 if t < tc else post
            f = lambda dl, wr: (wr, ws / (2 * s["H_s"]) * (pm - pmax * math.sin(dl)))
            step = min(h, tc - t) if t < tc else h
            k1 = f(delta, w)
            k2 = f(delta + step / 2 * k1[0], w + step / 2 * k1[1])
            k3 = f(delta + step / 2 * k2[0], w + step / 2 * k2[1])
            k4 = f(delta + step * k3[0], w + step * k3[1])
            delta += step / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
            w += step / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
            t += step
            if delta > dmax and w > 0:
                return False
        return True

    lo, hi = 0.0, 1.5
    for _ in range(20):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if stable(mid) else (lo, mid)
    return lo


def evaluate(p, d: Design):
    if len(d.conductors) != 5 or any(c not in CONDUCTORS for c in d.conductors) or len(d.capacitor_mvar) != 4:
        return [check("設計欄位完整", 0, False, "5 條導線、4 組電容", "依表列名稱與數量填寫")], {}
    checks = [check("電壓設定範圍", d.slack_vm_pu, all(0.98 <= v <= 1.05 for v in (d.slack_vm_pu, d.gen_vm_pu)),
                    "0.98~1.05", "調回範圍"),
              check("電容量非負且 <=30 Mvar", max(d.capacitor_mvar),
                    all(0 <= q <= 30 for q in d.capacitor_mvar), "0~30", "調回範圍")]
    net = build(p, d)
    try:
        vmin, vmax, load, loss = solve(net)
    except pp.LoadflowNotConverged:
        return checks + [check("潮流收斂", 0, False, "收斂", "加大導線或增加電容")], {}
    checks += [check("正常最低電壓 pu", vmin, vmin >= 0.95, ">= 0.95", "增加電容或加大導線"),
               check("正常最高電壓 pu", vmax, vmax <= 1.05, "<= 1.05", "減少電容或降低電壓設定"),
               check("正常最大線路負載 %", load, load <= 80, "<= 80", "加大導線")]
    worst = [9, 0, 0]
    for i in net.line.index:
        n1 = build(p, d)
        n1.line.at[i, "in_service"] = False
        try:
            a, b, c, _ = solve(n1)
        except pp.LoadflowNotConverged:
            a, b, c = 0, 0, 999
        worst = [min(worst[0], a), max(worst[1], b), max(worst[2], c)]
    checks += [check("N-1 最低電壓 pu", worst[0], worst[0] >= 0.92, ">= 0.92", "增加末端電容或加大環路導線"),
               check("N-1 最高電壓 pu", worst[1], worst[1] <= 1.05, "<= 1.05", "降低電壓設定或減少電容"),
               check("N-1 最大線路負載 %", worst[2], worst[2] <= 100, "<= 100", "加大靠近電源端導線")]
    cct = critical_clearing_time(p["stability"])
    tc = d.breaker_cycles / 60
    checks.append(check("故障清除時間 s", tc, d.breaker_cycles in BREAKER_CYCLES and tc <= cct / 1.2,
                        f"<= {cct / 1.2:.3f}", "改用更快的斷路器/保護"))
    return checks, {"line_loss_MW": round(loss, 3), "CCT_s": round(cct, 3)}


def baseline(p):
    names = list(CONDUCTORS)
    best = None
    for name in names:
        for share in (0.5, 0.8, 1.0, 0.3, 0.0):
            for vm in (1.03, 1.02, 1.04, 1.01):
                q = {l["bus"]: round(l["mvar"] * share, 1) for l in p["loads"]}
                d = Design(conductors=[name] * 5, capacitor_mvar=[q[i] for i in range(1, 5)],
                           slack_vm_pu=vm, gen_vm_pu=vm, breaker_cycles=3)
                best = d
                if passed(evaluate(p, d)[0]):
                    return d
    return best


def diagram(p, d):
    lines = ["flowchart LR"]
    for ln, c in zip(p["lines"], d.conductors):
        lines.append(f'  B{ln["from"]}["BUS{ln["from"]}"] ---|"{c}, {ln["km"]}km"| B{ln["to"]}["BUS{ln["to"]}"]')
    lines.append(f'  G["G {p["gen_mw"]}MW"] --- B2')
    return "\n".join(lines)
