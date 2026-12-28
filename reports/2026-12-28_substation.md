# 2026-12-28 161/22kV 主變電站設計

**結果：全部通過**　｜　設計來源：內建基準解 (Gemini 呼叫失敗，本次未使用 AI)　｜　各輪未通過數：[]

## 題目
```json
{
  "system": "161 kV 雙回路受電、單匯流排分段；兩台 161/22 kV 主變，22 kV 分段運轉",
  "title": "示範機廠主變電站 161kV 開關設備單線圖",
  "dwg_no": "DEMO-GE-SS-S-001",
  "next_dwg": "DEMO-GE-SS-S-002",
  "substation_name": "台電 ○○ 變電所",
  "lines": [
    "○○～本站一路",
    "○○～本站二路"
  ],
  "ik_max_ka": 32.034,
  "ik_min_ka": 26.068,
  "load_MVA": [
    23,
    21
  ],
  "cable_m": 1100,
  "pct_z": 10,
  "iron_kw": 34,
  "copper_kw": 153,
  "requirements": {
    "N-1": "任一主變停用時，另一台 ONAF 容量 >= 兩段總負載",
    "斷路器啟斷容量": "額定啟斷電流 >= 最大三相故障電流 x 1.1",
    "匯流排與GIS額定電流": "線路、匯流排需能承載兩台主變 ONAF 滿載電流 x 1.25",
    "22kV故障電流_max_kA": 25,
    "CT一次額定": "線路/匯流排 CT >= 全站滿載電流；主變 bay CT >= 1.25x 單台滿載; 計量 CT 介於 1.25x~8x 單台滿載",
    "電纜": "161kV 電纜載流量 >= 全站滿載；22kV 電纜每條 500A x 根數 >= 主變 ONAF 電流"
  }
}
```
## 系統單線圖
![系統單線圖](2026-12-28_substation_sld.svg)
## 設計值
```json
{
  "transformer_mva_onan": 40,
  "gis_rated_a": 1250,
  "gis_breaking_ka": 40.0,
  "bus_rated_a": 1250,
  "ct_line_primary": 400,
  "ct_bus_primary": 400,
  "ct_xfmr_primary": 300,
  "ct_metering_primary": 300,
  "hv_cable_mm2": 250,
  "lv_cables_per_phase": 3
}
```
## 驗算

| 項目 | 計算值 | 限制 | 判定 |
|---|---|---|---|
| N-1 主變容量 MVA | 50 | >= 44 | 通過 |
| GIS 啟斷容量 kA | 40 | >= 35.2 | 通過 |
| GIS 額定電流 A | 1250 | >= 448 | 通過 |
| 匯流排額定電流 A | 1250 | >= 448 | 通過 |
| 22kV 故障電流 kA | 10.0474 | <= 25 | 通過 |
| CT 一次值為標準品 | 1 | [100, 200, 300, 400, 500, 600, 800, 1000, 1200, 1500, 2000, 2500, 3000] | 通過 |
| 線路 CT A | 400 | 359~3000 | 通過 |
| 匯流排側 CT A | 400 | 359~3000 | 通過 |
| 主變 bay CT A | 300 | 224~3000 | 通過 |
| 計量 CT A | 300 | 224~1434 | 通過 |
| 161kV 電纜載流量 A | 450 | >= 359 | 通過 |
| 22kV 電纜總載流量 A | 1500 | >= 1312 | 通過 |

## 計算結果
```json
{
  "I_161kV_per_TR_A": 179.3,
  "I_161kV_total_A": 358.6,
  "I_22kV_per_TR_A": 1312.2,
  "Ik_22kV_kA": 10.05,
  "TR_loading_N_pct": [
    46.0,
    42.0
  ]
}
```
## 設計說明 (AI 撰寫)
（文字說明產生失敗：400 INVALID_ARGUMENT. {'error': {'code': 400, 'message': 'API key not valid. Please pass a valid API key.', 'status': 'INVALID_ARGUMENT', 'details': [{'@type': 'type.googleapis.com/google.rpc.ErrorInfo', 'reason': 'API_KEY_INVALID', 'domain': 'googleapis.com', 'metadata': {'service': 'generativelanguage.googleapis.com'}}, {'@type': 'type.googleapis.com/google.rpc.LocalizedMessage', 'locale': 'en-US', 'message': 'API key not valid. Please pass a valid API key.'}]}}）

> 練習與初步評估用。設備參數為典型假設值，不可直接作為施工或送審依據。