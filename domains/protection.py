"""短路計算 (pandapower IEC 60909) 與過電流保護協調 (IEC 60255 標準反時限)。"""
import math

import numpy as np
import pandapower as pp
import pandapower.shortcircuit as sc
from pydantic import BaseModel, Field

from .common import check
from .sld import SLD
from .tables import CABLES, DERATING, ICU_KA, TRANSFORMERS

KEY, TITLE = "protection", "短路與保護協調"
V = 380.0


class Design(BaseModel):
    main_icu_ka: int = Field(description=f"限 {ICU_KA}")
    feeder_icu_ka: int = Field(description=f"限 {ICU_KA}")
    main_pickup_a: float = Field(description="主斷路器反時限始動電流 A (380V側)")
    main_tms: float = Field(description="0.05~1.0")
    main_short_time_pickup_a: float = Field(description="短延時始動電流 A")
    main_short_time_delay_s: float = Field(description="短延時 s，0.05~1.0")
    feeder_pickup_a: float
    feeder_tms: float = Field(description="0.05~1.0")
    feeder_inst_pickup_a: float = Field(description="瞬時元件始動電流 A，動作時間固定 0.03 s")


def make_problem(rng):
    kva = rng.choice([750, 1000, 1500, 2000])
    feeder_a = rng.randrange(150, 401, 10)
    size = next(s for s, v in CABLES.items() if v[0] * 2 * DERATING >= feeder_a * 1.5)
    return {
        "system": "22.8 kV / 380 V，60 Hz；拓樸: 電源 - 變壓器 - 主斷路器 - 主匯流排 - 分路斷路器 - 電纜 - 分電盤",
        "source_fault_MVA_max": rng.choice([250, 350, 500]), "source_fault_MVA_min": 150,
        "transformer_kVA": kva, "transformer_pct_Z": TRANSFORMERS[kva][0],
        "main_load_A": round(kva * 1000 / (math.sqrt(3) * V) * rng.uniform(0.6, 0.75)),
        "feeder_load_A": feeder_a,
        "feeder_cable": {"mm2": size, "runs": 2, "length_m": rng.randrange(40, 121, 10)},
        "requirements": {
            "啟斷容量": "Icu >= 安裝點最大三相短路電流",
            "始動電流": "1.25x負載 <= pickup；主斷路器 pickup <= 1.5x變壓器額定電流；分路 pickup <= 電纜降額載流量",
            "靈敏度": "最小兩相短路電流 / 反時限 pickup >= 1.5",
            "協調時間間隔_s": "全電流範圍 (分路pickup 至 匯流排最大短路) 主與分路動作時間差 >= 0.3",
            "主斷路器匯流排故障跳脫時間_max_s": 1.0,
            "電纜熱容量": "S >= I*sqrt(t)/143 (每條導體，I 為分攤電流)",
        },
        "curve": "t = TMS*0.14/((I/Is)^0.02 - 1)",
    }


def short_circuit(p):
    net = pp.create_empty_network(f_hz=60)
    hv, lv, end = pp.create_bus(net, 22.8), pp.create_bus(net, V / 1000), pp.create_bus(net, V / 1000)
    pp.create_ext_grid(net, hv, s_sc_max_mva=p["source_fault_MVA_max"], s_sc_min_mva=p["source_fault_MVA_min"],
                       rx_max=0.1, rx_min=0.1)
    kva = p["transformer_kVA"]
    cu = TRANSFORMERS[kva][1]
    pp.create_transformer_from_parameters(
        net, hv, lv, sn_mva=kva / 1000, vn_hv_kv=22.8, vn_lv_kv=V / 1000, vk_percent=p["transformer_pct_Z"],
        vkr_percent=cu / kva * 100, pfe_kw=TRANSFORMERS[kva][2], i0_percent=0.3, vector_group="Dyn")
    c = p["feeder_cable"]
    _, r, x = CABLES[c["mm2"]]
    pp.create_line_from_parameters(net, lv, end, c["length_m"] / 1000, r_ohm_per_km=r, x_ohm_per_km=x,
                                   c_nf_per_km=0, max_i_ka=1, parallel=c["runs"], endtemp_degree=90)
    out = {}
    sc.calc_sc(net, fault="3ph", case="max", lv_tol_percent=6)
    out["ik3_bus_ka"], out["ik3_end_ka"] = (float(net.res_bus_sc.ikss_ka[b]) for b in (lv, end))
    sc.calc_sc(net, fault="2ph", case="min", lv_tol_percent=6)
    out["ik2min_bus_ka"], out["ik2min_end_ka"] = (float(net.res_bus_sc.ikss_ka[b]) for b in (lv, end))
    return out


def t_idmt(i, pickup, tms):
    return tms * 0.14 / ((i / pickup) ** 0.02 - 1) if i > pickup * 1.001 else math.inf


def t_main(i, d):
    t = t_idmt(i, d.main_pickup_a, d.main_tms)
    return min(t, d.main_short_time_delay_s) if i >= d.main_short_time_pickup_a else t


def t_feeder(i, d):
    t = t_idmt(i, d.feeder_pickup_a, d.feeder_tms)
    return min(t, 0.03) if i >= d.feeder_inst_pickup_a else t


def evaluate(p, d: Design):
    f = short_circuit(p)
    bus, end = f["ik3_bus_ka"] * 1000, f["ik3_end_ka"] * 1000
    rated = p["transformer_kVA"] * 1000 / (math.sqrt(3) * V)
    c = p["feeder_cable"]
    iz = CABLES[c["mm2"]][0] * c["runs"] * DERATING
    checks = []
    for label, icu in (("主", d.main_icu_ka), ("分路", d.feeder_icu_ka)):
        checks.append(check(f"{label}斷路器 Icu kA", icu, icu in ICU_KA and icu >= bus / 1000,
                            f">= {bus / 1000:.1f}", "提高啟斷容量"))
    tms_ok = all(0.05 <= t <= 1.0 for t in (d.main_tms, d.feeder_tms)) and 0.05 <= d.main_short_time_delay_s <= 1.0
    checks.append(check("設定值在可調範圍", int(tms_ok), tms_ok, "TMS、短延時 0.05~1.0", "調回範圍內"))
    checks += [
        check("主 pickup A", d.main_pickup_a, 1.25 * p["main_load_A"] <= d.main_pickup_a <= 1.5 * rated,
              f"{1.25 * p['main_load_A']:.0f}~{1.5 * rated:.0f}", "調整至範圍內"),
        check("分路 pickup A", d.feeder_pickup_a, 1.25 * p["feeder_load_A"] <= d.feeder_pickup_a <= iz,
              f"{1.25 * p['feeder_load_A']:.0f}~{iz:.0f}", "調整至範圍內"),
    ]
    s_main = f["ik2min_bus_ka"] * 1000 / d.main_pickup_a
    s_feed = f["ik2min_end_ka"] * 1000 / d.feeder_pickup_a
    checks += [check("主保護靈敏度", s_main, s_main >= 1.5, ">= 1.5", "降低主 pickup"),
               check("分路末端靈敏度", s_feed, s_feed >= 1.5, ">= 1.5", "降低分路 pickup")]
    # 階梯點前後都取樣，避免漏掉最小時間差
    edges = [e * k for e in (d.main_short_time_pickup_a, d.feeder_inst_pickup_a) for k in (0.999, 1.001)]
    currents = [i for i in [*np.geomspace(d.feeder_pickup_a * 1.05, bus, 400), *edges]
                if d.feeder_pickup_a * 1.05 <= i <= bus]
    margins = [(t_main(i, d) - t_feeder(i, d), i) for i in currents if math.isfinite(t_main(i, d))]
    margin, at = min(margins) if margins else (-1.0, 0)
    checks.append(check("最小協調時間差 s", margin, margin >= 0.3, ">= 0.3",
                        f"在 {at:.0f} A 不足；加大主 TMS/短延時，或調整分路曲線與瞬時值"))
    tm = t_main(f["ik2min_bus_ka"] * 1000, d)
    tm_max = max(tm, t_main(bus, d))
    checks.append(check("匯流排故障主跳脫時間 s", min(tm_max, 999), tm_max <= 1.0, "<= 1.0", "縮短短延時或降低短延時始動值"))
    t_clear = t_feeder(bus, d)
    s_req = bus / c["runs"] * math.sqrt(min(t_clear, 999)) / 143
    checks.append(check("電纜熱容量所需截面 mm2", s_req, s_req <= c["mm2"], f"<= {c['mm2']}", "讓分路瞬時元件更快動作"))
    metrics = {k: round(v, 2) for k, v in f.items()}
    metrics.update(rated_A=round(rated), feeder_Iz_A=round(iz), t_feeder_at_bus_fault_s=round(min(t_clear, 999), 3))
    return checks, metrics


def baseline(p):
    f = short_circuit(p)
    icu = next(i for i in ICU_KA if i >= f["ik3_bus_ka"])
    mp = round(1.3 * p["main_load_A"])
    fp = round(1.3 * p["feeder_load_A"])
    inst = round(min(8 * fp, f["ik2min_end_ka"] * 800))
    st = round(min(max(1.3 * inst, 4 * mp), f["ik2min_bus_ka"] * 800))
    return Design(main_icu_ka=icu, feeder_icu_ka=icu, main_pickup_a=mp, main_tms=0.4,
                  main_short_time_pickup_a=st, main_short_time_delay_s=0.4,
                  feeder_pickup_a=fp, feeder_tms=0.1, feeder_inst_pickup_a=inst)


def diagram(p, d):
    c = p["feeder_cable"]
    s = SLD(760, 700, "短路與保護協調 系統單線圖")
    x = 260
    s.grid(x, 75)
    s.texts(x + 34, 70, ["22.8 kV 電源", f"短路容量 {p['source_fault_MVA_min']}~{p['source_fault_MVA_max']} MVA"])
    s.line((x, 95), (x, 148))
    s.transformer(x, 175)
    s.texts(x + 34, 170, [f"TR {p['transformer_kVA']} kVA  Dyn", f"22.8kV/380V  %Z={p['transformer_pct_Z']}"])
    s.line((x, 202), (x, 330))
    s.breaker(x, 260)
    s.texts(x + 24, 232, [f"主 CB  Icu {d.main_icu_ka} kA",
                          f"LT: Is={d.main_pickup_a:g} A, TMS={d.main_tms:g}",
                          f"ST: {d.main_short_time_pickup_a:g} A / {d.main_short_time_delay_s:g} s",
                          f"負載電流 {p['main_load_A']} A"])
    s.bus(70, 690, 330, "380 V 主匯流排")
    s.line((x, 330), (x, 530))
    s.breaker(x, 385)
    s.texts(x + 24, 362, [f"分路 CB  Icu {d.feeder_icu_ka} kA",
                          f"LT: Is={d.feeder_pickup_a:g} A, TMS={d.feeder_tms:g}",
                          f"INST: {d.feeder_inst_pickup_a:g} A / 0.03 s"])
    s.text(x + 14, 475, f"電纜 {c['runs']}×{c['mm2']} mm²，{c['length_m']} m")
    s.bus(170, 350, 530)
    s.load(x, 530)
    s.text(x, 590, f"分電盤 {p['feeder_load_A']} A", anchor="middle")
    f = short_circuit(p)
    s.texts(480, 312, [f"Ik3 max = {f['ik3_bus_ka']:.1f} kA", ])
    s.texts(480, 352, [f"Ik2 min = {f['ik2min_bus_ka']:.1f} kA"])
    s.texts(370, 525, [f"Ik3 max = {f['ik3_end_ka']:.1f} kA", f"Ik2 min = {f['ik2min_end_ka']:.1f} kA"])
    return s.svg()
