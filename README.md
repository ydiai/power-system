# 每日電力系統設計 Agent (Python + Gemini API)

每天自動出一題、設計、驗算、寫報告。六個領域依日期輪替。

| 代號 | 領域 | 驗算內容 |
|---|---|---|
| distribution | 工業/建築配電 | 變壓器負載率、功因、啟斷容量、Ib<=In<=Iz、壓降 |
| protection | 短路與保護協調 | IEC 60909 短路、反時限協調、靈敏度、電纜熱容量 |
| loadflow | 潮流與穩定度 | 69kV 環路潮流、N-1、swing equation 求 CCT |
| substation | 161/22kV 主變電站 | 主變 N-1、啟斷容量、GIS/匯流排額定、22kV 故障電流、CT 比值、電纜 |
| swgr22 | 22kV 開關設備 | 匯流排/VCB 額定、啟斷容量、CT 比值、電纜熱容量、濾波器共振頻率 (僅列值) |
| renewable | 再生能源與儲能 | 24h PV+儲能調度、削峰、逆送、併接點電壓、投資上限 |

分工：Gemini 選設計參數與寫說明；所有判定由 Python 計算。不合格會帶著失敗項目重改（預設 5 輪），
仍不過就改附內建基準解並在報告標示。

## 指令模式：一句話出單線圖
    export GEMINI_API_KEY=你的金鑰
    python command.py "22.8kV 雙回路受電，兩台 2000kVA 降 380V，母聯常開，750kVA 柴油發電機經 ATS 供緊急盤，含 UPS 與 DC110V 直流盤"
    python command.py                              # 互動模式，可接著說「TR-1 改 2500kVA」
    python command.py "加一個 3.45kV 盤" --spec reports/某圖.json
    python command.py --spec examples/demo.json    # 不用 API key 的示範

圖面含抽出式斷路器、CT/PT、保護電驛代號、NGR、ZCT、VFD/MS 與盤框 (典型配置，見 domains/drawing_rules.md)。
示範：`python command.py --spec examples/plant.json`

Gemini 只把指令轉成系統架構 (JSON)；容量、斷路器、電纜、故障電流與排版由 Python 處理。
每次輸出 .svg、.dxf、.md (驗算) 與 .json (架構，可手改後重畫)。指令沒講的內容由 AI 假設，會列在圖面下方。

## 指定主題
    python agent.py --topic "半導體廠"     # 有 GEMINI_API_KEY：依主題設計
    python agent.py --topic 醫院           # 沒有金鑰：內建範本 (醫院、資料中心、工廠、商辦大樓)

GitHub 上：Actions -> daily-power-design -> Run workflow，在 topic 欄填主題。

## 本機執行
    pip install -r requirements.txt
    python agent.py --offline --domain all      # 不用 API key，先確認環境
    export GEMINI_API_KEY=你的金鑰              # Windows PowerShell: $env:GEMINI_API_KEY="..."
    python agent.py                             # 今天的題目
    python agent.py --domain protection --date 2027-01-05

模型預設 gemini-3.8-flash，可用環境變數 GEMINI_MODEL 更換。金鑰在 Google AI Studio 申請；額度與費用以官方頁面為準。

## GitHub Actions 每日排程
1. 將本資料夾內容放到 repo 根目錄（含 .github）。
2. Settings -> Secrets and variables -> Actions 新增 secret `GEMINI_API_KEY`。
3. Actions 頁面手動執行一次 `daily-power-design` 測試。報告會 commit 到 reports/。

## 單線圖
每份報告同時產生 `reports/日期_領域_sld.svg`，可用瀏覽器開啟，報告內也會嵌入。
內容依設計值自動繪製；屬示意圖，未畫 CT/PT、接地、隔離開關，不是施工圖。

### 主變電站單線圖 (substation)
含受電、GIS、CT/PT、DS/ES、電驛盤、跳脫與閉鎖迴路、主變及圖名欄，另輸出 DXF (R2010，字型 msjh.ttc)。
版面依使用者提供的範例圖逐區描繪，畫法與設備代號整理在 `domains/substation_rules.md` (會一併提供給 Gemini)。
版型固定為雙回路受電、單匯流排分段、兩台主變。圖名、線路名、圖號在 domains/substation.py 的 make_problem 修改。
保護與控制迴路是固定的典型配置，不隨驗算結果改變，Python 也不驗證其正確性。

    python agent.py --domain substation

### 22kV 開關設備單線圖 (swgr22)
H04~H12 盤 (兩路進線、母聯、匯流排 PT、LTGA/LTGB、LTA/LTB、HF1/HF2)，另輸出 DXF。
版面依使用者提供的範例圖描繪，代號整理在 `domains/swgr22_rules.md`。保護與控制迴路固定，Python 不驗證其正確性。

    python agent.py --domain swgr22

## 限制
- 電纜、變壓器、導線、單價等參數是典型假設值 (domains/tables.py 與各模組)，非法規表格。
- 短路不含馬達貢獻與接地故障；保護曲線只做標準反時限。
- 穩定度為單機無限匯流排古典模型，和潮流網路是兩個獨立子題。
- 儲能為固定削峰規則，未做電價套利最佳化。
