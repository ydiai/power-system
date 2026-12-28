# 2026-12-28 短路與保護協調設計

**結果：全部通過**　｜　設計來源：內建基準解 (offline)　｜　各輪未通過數：[0]

## 題目
```json
{
  "system": "22.8 kV / 380 V，60 Hz；拓樸: 電源 - 變壓器 - 主斷路器 - 主匯流排 - 分路斷路器 - 電纜 - 分電盤",
  "source_fault_MVA_max": 500,
  "source_fault_MVA_min": 150,
  "transformer_kVA": 750,
  "transformer_pct_Z": 5.0,
  "main_load_A": 818,
  "feeder_load_A": 210,
  "feeder_cable": {
    "mm2": 60,
    "runs": 2,
    "length_m": 60
  },
  "requirements": {
    "啟斷容量": "Icu >= 安裝點最大三相短路電流",
    "始動電流": "1.25x負載 <= pickup；主斷路器 pickup <= 1.5x變壓器額定電流；分路 pickup <= 電纜降額載流量",
    "靈敏度": "最小兩相短路電流 / 反時限 pickup >= 1.5",
    "協調時間間隔_s": "全電流範圍 (分路pickup 至 匯流排最大短路) 主與分路動作時間差 >= 0.3",
    "主斷路器匯流排故障跳脫時間_max_s": 1.0,
    "電纜熱容量": "S >= I*sqrt(t)/143 (每條導體，I 為分攤電流)"
  },
  "curve": "t = TMS*0.14/((I/Is)^0.02 - 1)"
}
```
## 單線圖
```mermaid
flowchart TD
  G["22.8kV 電源 500 MVA"] --> T["TR 750 kVA"]
  T -->|"主 CB 25kA, Is=1063A"| B["380V 匯流排"]
  B -->|"分路 CB 25kA, Is=273A"| P["分電盤 (2x60mm2, 60m)"]
```
## 設計值
```json
{
  "main_icu_ka": 25,
  "feeder_icu_ka": 25,
  "main_pickup_a": 1063.0,
  "main_tms": 0.4,
  "main_short_time_pickup_a": 4252.0,
  "main_short_time_delay_s": 0.4,
  "feeder_pickup_a": 273.0,
  "feeder_tms": 0.1,
  "feeder_inst_pickup_a": 2184.0
}
```
## 驗算

| 項目 | 計算值 | 限制 | 判定 |
|---|---|---|---|
| 主斷路器 Icu kA | 25 | >= 23.9 | 通過 |
| 分路斷路器 Icu kA | 25 | >= 23.9 | 通過 |
| 設定值在可調範圍 | 1 | TMS、短延時 0.05~1.0 | 通過 |
| 主 pickup A | 1063 | 1022~1709 | 通過 |
| 分路 pickup A | 273 | 262~320 | 通過 |
| 主保護靈敏度 | 16.0421 | >= 1.5 | 通過 |
| 分路末端靈敏度 | 31.0031 | >= 1.5 | 通過 |
| 最小協調時間差 s | 0.37 | >= 0.3 | 通過 |
| 匯流排故障主跳脫時間 s | 0.4 | <= 1.0 | 通過 |
| 電纜熱容量所需截面 mm2 | 14.4653 | <= 60 | 通過 |

## 計算結果
```json
{
  "ik3_bus_ka": 23.89,
  "ik3_end_ka": 12.73,
  "ik2min_bus_ka": 17.05,
  "ik2min_end_ka": 8.46,
  "rated_A": 1140,
  "feeder_Iz_A": 320,
  "t_feeder_at_bus_fault_s": 0.03
}
```
## 設計說明 (AI 撰寫)
（offline 模式不產生文字說明）

> 練習與初步評估用。設備參數為典型假設值，不可直接作為施工或送審依據。