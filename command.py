"""指令模式：一句話產生單線圖。

    python command.py "22.8kV 受電，兩台 1500kVA 降 380V，母聯常開，柴油發電機供緊急盤"
    python command.py                      # 互動模式，可連續下指令修改
    python command.py --spec 某圖.json     # 不呼叫 API，依 JSON 重畫
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from domains.autosld import draw
from domains.netspec import Spec, analyze, validate
from topics import NAMES, template

ROOT = Path(__file__).parent

PROMPT = """你是資深電力系統設計工程師。把使用者的指令轉成單線圖的系統架構 (只回傳 schema 欄位)。
規則：
- 每個盤或匯流排是一個 bus；台電受電是掛在最高壓 bus 的 utility source。
- 升降壓用 link kind=transformer；同電壓的分路盤用 feeder；母聯用 tie (一般 normally_open=true)。
- ATS：在被供電的 bus 上接兩條 kind=ats 的 link (常用、備用各一，備用 normally_open=true)。
- 柴油發電機是 generator source，掛在它自己的發電機盤 bus，再由該 bus 接出。
- UPS 用 link kind=ups；直流系統用 kind=charger 接到 dc=true 的 bus，蓄電池是該 bus 的 battery source。
- ADP、DDP 等分電盤依指令與電壓建 bus；指令沒說明 ADP/DDP 為交流或直流時，自行判斷並寫入 assumptions。
- 容量未指定填 0，由程式計算。指令沒給的負載、電壓、數量要合理假設，每一項都寫進 assumptions。
- 馬達有指定變頻或磁力開關時填 starter。
- 不要自行計算電流、短路或斷路器規格；CT、PT、電驛、NGR 由程式依慣例繪製。
"""


def build_spec(command, llm, previous=None, rounds=3):
    prompt = PROMPT + "\n繪圖與設計慣例：\n" + (ROOT / "domains" / "drawing_rules.md").read_text(encoding="utf-8")
    if previous:
        prompt += f"\n目前架構：\n{previous.model_dump_json()}\n請依新指令修改，未提到的部分保持不變。\n"
    prompt += f"\n指令：{command}\n"
    errors = []
    for _ in range(rounds):
        extra = f"\n上一版錯誤，請修正：{json.dumps(errors, ensure_ascii=False)}" if errors else ""
        spec = llm.design(prompt + extra, Spec)
        errors = validate(spec)
        if not errors:
            return spec
    raise ValueError("架構仍不合理：" + "；".join(errors))


TOPIC = ("主題：{}。請以資深工程師身分規劃此類場所完整且典型的電力系統 (受電、變壓器、低壓盤、重要負載、"
         "備用電源與直流控制電源依場所需要配置)，title 填主題名稱加「電力系統單線圖」。")


def topic_spec(topic, llm=None):
    """指定主題。有 API key 由 Gemini 設計；否則用內建範本。"""
    if llm is None and os.environ.get("GEMINI_API_KEY"):
        from llm import Gemini
        llm = Gemini()
    if llm:
        return build_spec(TOPIC.format(topic), llm)
    spec = template(topic)
    if spec is None:
        raise SystemExit(f"沒有 GEMINI_API_KEY 時只支援內建主題：{NAMES}")
    print("未設定 GEMINI_API_KEY，使用內建範本。")
    return spec


def render(spec, outdir=None, stem=None):
    errors = validate(spec)
    if errors:
        raise ValueError("；".join(errors))
    res = analyze(spec)
    now = dt.datetime.now(ZoneInfo("Asia/Taipei"))
    stem = stem or f"cmd_{now:%Y%m%d_%H%M%S}"
    outdir = Path(outdir or ROOT / "reports")
    outdir.mkdir(parents=True, exist_ok=True)
    drawing = draw(spec, res, now.date().isoformat())
    (outdir / f"{stem}.svg").write_text(drawing.svg(), encoding="utf-8")
    drawing.save_dxf(outdir / f"{stem}.dxf")
    (outdir / f"{stem}.json").write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    fails = [c for c in res["checks"] if not c.ok]
    md = [f"# {spec.title}", "", f"**{'驗算通過' if not fails else f'{len(fails)} 項不通過，不可採用'}**", "",
          "| 項目 | 計算值 | 限制 | 判定 |", "|---|---|---|---|"]
    md += [f"| {c.name} | {c.value:g} | {c.limit} | {'通過' if c.ok else '**不通過** ' + c.hint} |" for c in res["checks"]]
    md += ["", "## 假設事項"] + [f"- {a}" for a in spec.assumptions]
    (outdir / f"{stem}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return outdir / stem, fails


def report(path, fails):
    print(f"單線圖：{path}.svg / .dxf　驗算：{path}.md　架構：{path}.json")
    for c in fails:
        print(f"  不通過：{c.name} = {c.value:g} (限制 {c.limit})；{c.hint}")


def main():
    ap = argparse.ArgumentParser(description="一句指令產生單線圖")
    ap.add_argument("command", nargs="?", help="指令；不給則進入互動模式")
    ap.add_argument("--topic", help="指定主題，例如 醫院、資料中心")
    ap.add_argument("--spec", help="既有架構 JSON：單獨使用為重畫，搭配指令為修改")
    a = ap.parse_args()
    if a.topic:
        report(*render(topic_spec(a.topic)))
        return
    spec = Spec.model_validate_json(Path(a.spec).read_text(encoding="utf-8")) if a.spec else None
    if spec and not a.command:
        report(*render(spec))
        return
    from llm import Gemini
    llm = Gemini()
    if a.command:
        report(*render(build_spec(a.command, llm, spec)))
        return
    print("輸入指令產生單線圖，再輸入可繼續修改；輸入 new 重新開始，空行結束。")
    while text := input("> ").strip():
        if text == "new":
            spec = None
            continue
        try:
            spec = build_spec(text, llm, spec)
            report(*render(spec))
        except Exception as e:
            print(f"失敗：{e}")


if __name__ == "__main__":
    main()
