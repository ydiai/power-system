"""22 kV 開關設備：匯流排、VCB、CT、出線變壓器與諧波濾波器檢核。"""
import math
from pathlib import Path

from pydantic import BaseModel, Field

from .common import check
from .swgr22_sld import draw

KEY, TITLE = "swgr22", "22kV 開關設備"
KNOWLEDGE = (Path(__file__).parent / "swgr22_rules.md").read_text(encoding="utf-8")
BUS_A, VCB_A, KA = [1250, 1600, 2000, 2500, 3150], [630, 1250, 1600, 2000, 2500], [12.5, 16, 20, 25, 31.5]
CT = [50, 75, 100, 150, 200, 300, 400, 600, 800, 1000, 1200, 1600, 2000, 2500, 3000]


class Design(BaseModel):
    bus_a: int = Field(description=f"限 {BUS_A}")
    incomer_a: int = Field(description=f"進線與母聯 VCB 額定，限 {VCB_A}")
    feeder_a: int = Field(description=f"饋線 VCB 額定，限 {VCB_A}")
    breaking_ka: float = Field(description=f"限 {KA}")
    ct_incomer: int = Field(description=f"進線 CT 一次值 (二次 1A)，限 {CT}")
    ct_transformer: int = Field(description=f"變壓器饋線 CT 一次值，限 {CT}")
    ct_filter: int = Field(description=f"濾波器饋線 CT 一次值，限 {CT}")


def make_problem(rng):
    return {
        "system": "22.8 kV 雙進線單匯流排分段 (BUS-A/BUS-B)，母聯平時開啟 (假設)",
        "title": "示範機廠主變電站 22kV 開關設備單線圖",
        "mtr_mva_onan": rng.choice([30, 40]), "mtr_pct_z": 10,
        "ik_161_ka": round(rng.uniform(25, 38), 3),
        "kva_gen": rng.choice([1500, 2000, 2500]), "kva_aux": rng.choice([300, 500, 750]), "pct_z": 6,
        "hf_r": 79.21, "hf_l_mh": 3.05, "hf_c_uf": 12.13,
        "requirements": {
            "匯流排/進線額定": ">= 主變 ONAF 滿載電流 x 1.1 (母聯投入時單台供全部)",
            "啟斷容量": ">= 22kV 三相故障電流 x 1.1", "CT": "一次值 >= 回路滿載電流 x 1.25，饋線 CT 不超過 VCB 額定",
            "進線CT": "不超過進線 VCB 額定",
        },
    }


def values(p):
    mva = p["mtr_mva_onan"]
    onaf = mva * 1.25
    i_in = onaf * 1000 / (math.sqrt(3) * 22)
    zs = mva / (math.sqrt(3) * 161 * p["ik_161_ka"])
    ik = mva / (math.sqrt(3) * 22) / (zs + p["mtr_pct_z"] / 100)
    i_gen = p["kva_gen"] * 1.333 / (math.sqrt(3) * 22)
    i_aux = p["kva_aux"] * 1.333 / (math.sqrt(3) * 22)
    f_res = 1 / (2 * math.pi * math.sqrt(p["hf_l_mh"] * 1e-3 * p["hf_c_uf"] * 1e-6))
    # 濾波器基波電流 (單相等效，電容與電抗串聯)
    xc, xl = 1 / (2 * math.pi * 60 * p["hf_c_uf"] * 1e-6), 2 * math.pi * 60 * p["hf_l_mh"] * 1e-3
    i_hf = 22800 / math.sqrt(3) / (xc - xl)
    return onaf, i_in, ik, i_gen, i_aux, f_res, i_hf


def evaluate(p, d: Design):
    _, i_in, ik, i_gen, i_aux, f_res, i_hf = values(p)
    i_tr = max(i_gen, i_aux)
    checks = [
        check("匯流排額定 A", d.bus_a, d.bus_a in BUS_A and d.bus_a >= 1.1 * i_in, f">= {1.1 * i_in:.0f}", "提高額定"),
        check("進線 VCB 額定 A", d.incomer_a, d.incomer_a in VCB_A and 1.1 * i_in <= d.incomer_a <= d.bus_a,
              f"{1.1 * i_in:.0f}~匯流排額定", "調整額定"),
        check("饋線 VCB 額定 A", d.feeder_a, d.feeder_a in VCB_A and d.feeder_a >= 1.25 * max(i_tr, i_hf),
              f">= {1.25 * max(i_tr, i_hf):.0f}", "提高額定"),
        check("啟斷容量 kA", d.breaking_ka, d.breaking_ka in KA and d.breaking_ka >= 1.1 * ik,
              f">= {1.1 * ik:.1f}", "提高啟斷容量"),
    ]
    for name, val, load, top in (("進線 CT", d.ct_incomer, i_in, d.incomer_a),
                                 ("變壓器饋線 CT", d.ct_transformer, i_tr, d.feeder_a),
                                 ("濾波器饋線 CT", d.ct_filter, i_hf, d.feeder_a)):
        checks.append(check(f"{name} A", val, val in CT and 1.25 * load <= val <= top,
                            f"{1.25 * load:.0f}~{top}", "調整比值"))
    s_min = ik * 1000 * math.sqrt(0.5) / 143
    checks.append(check("120mm2 電纜短路熱容量所需截面 (假設清除 0.5s)", s_min, s_min <= 120, "<= 120", "縮短清除時間或加大電纜"))
    metrics = {"I_進線_ONAF_A": round(i_in), "Ik_22kV_kA": round(ik, 2), "I_緊急系統變壓器_A": round(i_gen, 1),
               "I_所內變壓器_A": round(i_aux, 1), "濾波器基波電流_A": round(i_hf, 1),
               "濾波器LC共振頻率_Hz": round(f_res), "共振階次_60Hz": round(f_res / 60, 1),
               "LT變壓器380V側故障_kA(忽略電源阻抗)": [round(k / (math.sqrt(3) * 0.38 * p["pct_z"] / 100), 1) / 1
                                              for k in (p["kva_gen"] / 1000, p["kva_aux"] / 1000)]}
    return checks, metrics


def baseline(p):
    _, i_in, ik, i_gen, i_aux, _, i_hf = values(p)
    first = lambda seq, low: next(v for v in seq if v >= low)
    ct_inc = first(CT, 1.25 * i_in)
    inc = first(VCB_A, max(1.1 * i_in, ct_inc))    # VCB 額定需涵蓋進線 CT
    i_tr = max(i_gen, i_aux)
    return Design(bus_a=first(BUS_A, max(inc, 2000)), incomer_a=inc, feeder_a=first(VCB_A, 1.25 * max(i_tr, i_hf)),
                  breaking_ka=first(KA, 1.1 * ik), ct_incomer=ct_inc,
                  ct_transformer=first(CT, max(200, 1.25 * i_tr)), ct_filter=first(CT, max(600, 1.25 * i_hf)))


def drawing(p, d):
    return draw(p, {"bus_a": d.bus_a, "incomer_a": d.incomer_a, "feeder_a": d.feeder_a, "ka": f"{d.breaking_ka:g}",
                    "ct_in": d.ct_incomer, "ct_tr": d.ct_transformer, "ct_hf": d.ct_filter, "ct_87": 3000,
                    "in_cable": "2(3-1/C-400)", "dwg_cont": "DEMO-GE-SS-S-003", "prev_dwg": "DEMO-GE-SS-S-001",
                    "dg_dwg": ["DEMO-GE-SS-S-004", "DEMO-GE-SS-S-005"], "adp_dwg": "DEMO-GE-SS-S-006"})


def diagram(p, d):
    return drawing(p, d).svg()
