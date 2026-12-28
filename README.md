# 每日電力系統設計 Agent (Python + Gemini API)

每天自動出一題、設計、驗算、寫報告。四個領域依日期輪替。

| 代號 | 領域 | 驗算內容 |
|---|---|---|
| distribution | 工業/建築配電 | 變壓器負載率、功因、啟斷容量、Ib<=In<=Iz、壓降 |
| protection | 短路與保護協調 | IEC 60909 短路、反時限協調、靈敏度、電纜熱容量 |
| loadflow | 潮流與穩定度 | 69kV 環路潮流、N-1、swing equation 求 CCT |
| renewable | 再生能源與儲能 | 24h PV+儲能調度、削峰、逆送、併接點電壓、投資上限 |

分工：Gemini 選設計參數與寫說明；所有判定由 Python 計算。不合格會帶著失敗項目重改（預設 5 輪），
仍不過就改附內建基準解並在報告標示。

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

## 限制
- 電纜、變壓器、導線、單價等參數是典型假設值 (domains/tables.py 與各模組)，非法規表格。
- 短路不含馬達貢獻與接地故障；保護曲線只做標準反時限。
- 穩定度為單機無限匯流排古典模型，和潮流網路是兩個獨立子題。
- 儲能為固定削峰規則，未做電價套利最佳化。
