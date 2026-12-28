"""工廠太陽光電 + 儲能併網設計：24 小時調度模擬與併接點電壓檢討。"""
import math

import pandapower as pp
from pydantic import BaseModel, Field

from .common import check, passed

KEY, TITLE = "renewable", "再生能源與儲能"
PV = [0, 0, 0, 0, 0, 0, .05, .2, .42, .62, .76, .84, .86, .82, .72, .56, .36, .15, .02, 0, 0, 0, 0, 0]
LOAD = [.42, .40, .39, .39, .41, .45, .55, .70, .88, .95, .97, .96, .82, .93, .98, 1.0, .96, .88,
        .74, .68, .62, .55, .48, .44]
COST = {"pv_per_kwp": 40000, "bess_per_kwh": 12000, "pcs_per_kw": 6000}  # NTD，假設單價
ETA = 0.94  # 單向效率


class Design(BaseModel):
    pv_kwp: float
    bess_kwh: float
    bess_kw: float
    peak_target_kw: float = Field(description="放電控制目標：市電購電超過此值時放電；充電也不讓購電超過此值")
    pv_power_factor: float = Field(description="PV 逆變器功因 0.90~1.00 (吸收虛功抑制升壓)")


def make_problem(rng):
    peak = rng.randrange(1500, 4001, 100)
    light = round(rng.uniform(0.25, 0.45), 2)  # 假日負載比例
    base = {
        "system": "22.8 kV 併接，經 6 km 配電線；分析工作日與假日各一天",
        "load_peak_kW": peak, "load_pf": 0.9, "holiday_load_ratio": light,
        "workday_load_pu": LOAD, "pv_pu_per_kWp": PV,
        "unit_cost_NTD": COST,
        "requirements": {"工作日購電尖峰_max_kW": round(peak * 0.82), "逆送電力_max_kW": round(peak * 0.3),
                         "併接點電壓_pu": "0.97~1.03", "PV年自發用電占比下限_pct": 8,
                         "SOC": "10%~90%，每日首尾相同", "儲能C率_max": 0.5},
    }
    base["requirements"]["投資上限_NTD"] = round(
        peak * 0.4 * COST["pv_per_kwp"] + peak * 0.6 * COST["bess_per_kwh"] + peak * 0.25 * COST["pcs_per_kw"], -5)
    return base


def dispatch(load, pv, d):
    """回傳 (市電淨功率 kW, SOC)。重複模擬至 SOC 週期穩定；charge 為正。"""
    lo, hi = 0.1 * d.bess_kwh, 0.9 * d.bess_kwh
    soc = lo
    for _ in range(30):
        start, grid, socs = soc, [], []
        for l, g in zip(load, pv):
            net = l - g
            if net > d.peak_target_kw:  # 放電削峰
                p = -min(net - d.peak_target_kw, d.bess_kw, (soc - lo) * ETA)
                soc += p / ETA
            else:  # 以餘電或離峰裕度充電
                p = min(d.peak_target_kw - net, d.bess_kw, (hi - soc) / ETA)
                soc += p * ETA
            grid.append(net + p)
            socs.append(soc / d.bess_kwh if d.bess_kwh else 0)
        if abs(soc - start) < 1e-3:
            break
    return grid, socs


def voltages(p, grid, load, pv, d):
    net = pp.create_empty_network(f_hz=60)
    a, b = pp.create_bus(net, 22.8), pp.create_bus(net, 22.8)
    pp.create_ext_grid(net, a, vm_pu=1.0)
    pp.create_line_from_parameters(net, a, b, 6, r_ohm_per_km=0.16, x_ohm_per_km=0.35, c_nf_per_km=10, max_i_ka=0.4)
    idx = pp.create_load(net, b, 0)
    out = []
    qfac = math.tan(math.acos(d.pv_power_factor))
    for g, l, s in zip(grid, load, pv):
        net.load.at[idx, "p_mw"] = g / 1000
        net.load.at[idx, "q_mvar"] = (l * math.tan(math.acos(p["load_pf"])) + s * qfac) / 1000
        pp.runpp(net)
        out.append(float(net.res_bus.vm_pu[b]))
    return out


def evaluate(p, d: Design):
    req = p["requirements"]
    valid = (d.pv_kwp >= 0 and d.bess_kwh > 0 and d.bess_kw > 0 and d.peak_target_kw > 0
             and 0.9 <= d.pv_power_factor <= 1.0)
    if not valid:
        return [check("設計值合理", 0, False, "容量為正、功因 0.9~1.0", "修正欄位")], {}
    results = {}
    for day, ratio in (("workday", 1.0), ("holiday", p["holiday_load_ratio"])):
        load = [x * p["load_peak_kW"] * ratio for x in p["workday_load_pu"]]
        pv = [x * d.pv_kwp for x in p["pv_pu_per_kWp"]]
        grid, soc = dispatch(load, pv, d)
        results[day] = (load, pv, grid, soc, voltages(p, grid, load, pv, d))
    peak = max(results["workday"][2])
    export = max(0, -min(min(r[2]) for r in results.values()))
    vs = [v for r in results.values() for v in r[4]]
    # 年化：250 工作日、115 假日；逆送不計入自用
    weights = {"workday": 250, "holiday": 115}
    used = sum(weights[k] * (sum(r[1]) - sum(max(0, -g) for g in r[2])) for k, r in results.items())
    total = sum(weights[k] * sum(r[0]) for k, r in results.items())
    share = used / total * 100
    capex = d.pv_kwp * COST["pv_per_kwp"] + d.bess_kwh * COST["bess_per_kwh"] + d.bess_kw * COST["pcs_per_kw"]
    crate = d.bess_kw / d.bess_kwh
    checks = [
        check("工作日購電尖峰 kW", peak, peak <= req["工作日購電尖峰_max_kW"] + 0.5,
              f"<= {req['工作日購電尖峰_max_kW']}", "加大儲能或調整目標值"),
        check("最大逆送 kW", export, export <= req["逆送電力_max_kW"], f"<= {req['逆送電力_max_kW']}", "減少PV或加大儲能"),
        check("併接點最低電壓 pu", min(vs), min(vs) >= 0.97, ">= 0.97", "提高 PV 逆變器功因或削峰"),
        check("併接點最高電壓 pu", max(vs), max(vs) <= 1.03, "<= 1.03", "降低功因以吸收虛功或減少逆送"),
        check("PV 自發自用占比 %", share, share >= 8, ">= 8", "增加 PV"),
        check("儲能 C 率", crate, crate <= 0.5 + 1e-9, "<= 0.5", "增加容量或降低功率"),
        check("投資金額 NTD", capex, capex <= req["投資上限_NTD"], f"<= {req['投資上限_NTD']:.0f}", "縮減容量"),
    ]
    metrics = {"capex_NTD": round(capex),
               "workday_grid_kW": [round(x) for x in results["workday"][2]],
               "workday_SOC_pct": [round(x * 100) for x in results["workday"][3]]}
    return checks, metrics


def baseline(p):
    peak = p["load_peak_kW"]
    best = None
    for pvr in (0.3, 0.25, 0.35, 0.4):
        for kwh in (0.4, 0.5, 0.6):
            for tgt in (0.80, 0.78, 0.76):
                d = Design(pv_kwp=round(peak * pvr), bess_kwh=round(peak * kwh), bess_kw=round(peak * kwh * 0.4),
                           peak_target_kw=round(peak * tgt), pv_power_factor=0.98)
                best = d
                if passed(evaluate(p, d)[0]):
                    return d
    return best


def diagram(p, d):
    return "\n".join([
        "flowchart LR", '  G["台電 22.8kV"] -->|6 km| P["併接點"]', f'  P --> L["負載 {p["load_peak_kW"]} kW"]',
        f'  PV["PV {d.pv_kwp:g} kWp"] --> P', f'  P <--> B["BESS {d.bess_kw:g} kW / {d.bess_kwh:g} kWh"]'])
