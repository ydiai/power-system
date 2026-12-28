"""161/22 kV 主變電站一次系統設計。"""
import math
from pathlib import Path
from typing import List

from pydantic import BaseModel, Field

from .common import check
from .substation_sld import draw

KEY, TITLE = "substation", "161/22kV 主變電站"
KNOWLEDGE = (Path(__file__).parent / "substation_rules.md").read_text(encoding="utf-8")
MVA = {25: 31.25, 30: 37.5, 40: 50, 60: 75}  # ONAN: ONAF
GIS_A, GIS_KA = [1250, 2000, 3150], [31.5, 40, 50, 63]
CT_PRIMARY = [100, 200, 300, 400, 500, 600, 800, 1000, 1200, 1500, 2000, 2500, 3000]


class Design(BaseModel):
    transformer_mva_onan: int = Field(description=f"限 {list(MVA)}，兩台相同")
    gis_rated_a: int = Field(description=f"限 {GIS_A}")
    gis_breaking_ka: float = Field(description=f"限 {GIS_KA}")
    bus_rated_a: int = Field(description=f"限 {GIS_A}")
    ct_line_primary: int = Field(description=f"線路保護 CT 一次額定，限 {CT_PRIMARY}")
    ct_bus_primary: int = Field(description=f"匯流排側 CT，限 {CT_PRIMARY}")
    ct_xfmr_primary: int = Field(description=f"主變 bay CT，限 {CT_PRIMARY}")
    ct_metering_primary: int = Field(description=f"計量 CT，限 {CT_PRIMARY}")
    hv_cable_mm2: int = Field(description="161kV XLPE 電纜，限 [250, 400, 600, 800]")
    lv_cables_per_phase: int = Field(description="主變 22kV 側每相 400mm2 電纜條數 1~6")


HV_AMPACITY = {250: 450, 400: 580, 600: 730, 800: 860}  # A，假設值


def make_problem(rng):
    l1 = rng.randrange(14, 25)
    l2 = rng.randrange(14, 25)
    ik = round(rng.uniform(25, 38), 3)
    return {
        "system": "161 kV 雙回路受電、單匯流排分段；兩台 161/22 kV 主變，22 kV 分段運轉",
        "title": "示範機廠主變電站 161kV 開關設備單線圖", "dwg_no": "DEMO-GE-SS-S-001", "next_dwg": "DEMO-GE-SS-S-002",
        "substation_name": "台電 ○○ 變電所", "lines": ["○○～本站一路", "○○～本站二路"],
        "ik_max_ka": ik, "ik_min_ka": round(ik * rng.uniform(0.8, 0.86), 3),
        "load_MVA": [l1, l2], "cable_m": rng.randrange(300, 1501, 100),
        "pct_z": 10, "iron_kw": 34, "copper_kw": 153,
        "requirements": {
            "N-1": "任一主變停用時，另一台 ONAF 容量 >= 兩段總負載",
            "斷路器啟斷容量": "額定啟斷電流 >= 最大三相故障電流 x 1.1",
            "匯流排與GIS額定電流": "線路、匯流排需能承載兩台主變 ONAF 滿載電流 x 1.25",
            "22kV故障電流_max_kA": 25,
            "CT一次額定": "線路/匯流排 CT >= 全站滿載電流；主變 bay CT >= 1.25x 單台滿載; 計量 CT 介於 1.25x~8x 單台滿載",
            "電纜": "161kV 電纜載流量 >= 全站滿載；22kV 電纜每條 500A x 根數 >= 主變 ONAF 電流",
        },
    }


def evaluate(p, d: Design):
    m = d.transformer_mva_onan
    if m not in MVA:
        return [check("主變容量為表列值", m, False, str(list(MVA)), "改用表列容量")], {}
    f = MVA[m]
    total = sum(p["load_MVA"])
    i_one = f * 1000 / (math.sqrt(3) * 161)
    i_all = 2 * i_one
    i_lv = f * 1000 / (math.sqrt(3) * 22)
    # 22kV 三相短路 (以 ONAN 為阻抗基準，單台主變)
    zs = m / (math.sqrt(3) * 161 * p["ik_max_ka"])
    ik_lv = m / (math.sqrt(3) * 22) / (zs + p["pct_z"] / 100)
    cts = [d.ct_line_primary, d.ct_bus_primary, d.ct_xfmr_primary, d.ct_metering_primary]
    checks = [
        check("N-1 主變容量 MVA", f, f >= total, f">= {total}", "加大主變"),
        check("GIS 啟斷容量 kA", d.gis_breaking_ka,
              d.gis_breaking_ka in GIS_KA and d.gis_breaking_ka >= 1.1 * p["ik_max_ka"],
              f">= {1.1 * p['ik_max_ka']:.1f}", "提高啟斷容量"),
        check("GIS 額定電流 A", d.gis_rated_a, d.gis_rated_a in GIS_A and d.gis_rated_a >= 1.25 * i_all,
              f">= {1.25 * i_all:.0f}", "提高額定"),
        check("匯流排額定電流 A", d.bus_rated_a, d.bus_rated_a in GIS_A and d.bus_rated_a >= 1.25 * i_all,
              f">= {1.25 * i_all:.0f}", "提高額定"),
        check("22kV 故障電流 kA", ik_lv, ik_lv <= 25, "<= 25", "減小主變容量"),
        check("CT 一次值為標準品", int(all(c in CT_PRIMARY for c in cts)), all(c in CT_PRIMARY for c in cts),
              str(CT_PRIMARY), "改用標準值"),
    ]
    for name, val, low, high in (("線路 CT", d.ct_line_primary, i_all, 3000),
                                 ("匯流排側 CT", d.ct_bus_primary, i_all, 3000),
                                 ("主變 bay CT", d.ct_xfmr_primary, 1.25 * i_one, 3000),
                                 ("計量 CT", d.ct_metering_primary, 1.25 * i_one, 8 * i_one)):
        checks.append(check(f"{name} A", val, low <= val <= high, f"{low:.0f}~{high:.0f}", "調整比值"))
    amp = HV_AMPACITY.get(d.hv_cable_mm2, 0)
    checks += [
        check("161kV 電纜載流量 A", amp, amp >= i_all, f">= {i_all:.0f}", "加大電纜"),
        check("22kV 電纜總載流量 A", 500 * d.lv_cables_per_phase,
              1 <= d.lv_cables_per_phase <= 6 and 500 * d.lv_cables_per_phase >= i_lv, f">= {i_lv:.0f}", "增加條數"),
    ]
    metrics = {"I_161kV_per_TR_A": round(i_one, 1), "I_161kV_total_A": round(i_all, 1),
               "I_22kV_per_TR_A": round(i_lv, 1), "Ik_22kV_kA": round(ik_lv, 2),
               "TR_loading_N_pct": [round(x / f * 100, 1) for x in p["load_MVA"]]}
    return checks, metrics


def baseline(p):
    total = sum(p["load_MVA"])
    m = next(k for k, v in MVA.items() if v >= total)
    i_one = MVA[m] * 1000 / (math.sqrt(3) * 161)
    i_lv = MVA[m] * 1000 / (math.sqrt(3) * 22)
    ct = lambda low: next(c for c in CT_PRIMARY if c >= low)
    return Design(
        transformer_mva_onan=m, gis_rated_a=next(a for a in GIS_A if a >= 2.5 * i_one),
        gis_breaking_ka=next(k for k in GIS_KA if k >= 1.1 * p["ik_max_ka"]),
        bus_rated_a=next(a for a in GIS_A if a >= 2.5 * i_one), ct_line_primary=ct(2 * i_one),
        ct_bus_primary=ct(2 * i_one), ct_xfmr_primary=ct(1.25 * i_one), ct_metering_primary=ct(1.25 * i_one),
        hv_cable_mm2=next(s for s, a in HV_AMPACITY.items() if a >= 2 * i_one),
        lv_cables_per_phase=math.ceil(i_lv / 500))


def drawing(p, d):
    return draw(p, {
        "mva_onan": d.transformer_mva_onan, "mva_onaf": f"{MVA.get(d.transformer_mva_onan, 0):g}",
        "gis_a": d.gis_rated_a, "gis_ka": f"{d.gis_breaking_ka:g}", "bus_a": d.bus_rated_a,
        "hv_cable_mm2": d.hv_cable_mm2, "lv_cable": f"{d.lv_cables_per_phase}(3-1/C-400)SQ.MM",
        "ct": {"line": f"{d.ct_line_primary}/5A", "bus": f"{d.ct_bus_primary}/5A",
               "xfmr": f"{d.ct_xfmr_primary}/5A", "metering": f"{d.ct_metering_primary}/5A",
               "lv_bct": "2000/5A", "neutral": "1200/5A"},
    })


def diagram(p, d):
    return drawing(p, d).svg()
