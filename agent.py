"""每日電力系統設計 agent。

流程：依日期出題 -> Gemini 提出設計 -> Python 驗算 -> 不合格帶回饋重改 -> 輸出報告
"""
import argparse
import datetime as dt
import json
import random
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

from domains import DOMAINS
from domains.common import passed

ROOT = Path(__file__).parent
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)


def prompt_for(mod, problem, history):
    text = (f"你是資深電力系統設計工程師。領域：{mod.TITLE}。\n"
            "請依題目提出符合所有 requirements 的設計，在合格前提下力求經濟。只回傳 schema 指定的欄位。\n"
            f"題目：{json.dumps(problem, ensure_ascii=False)}\n")
    if getattr(mod, "KNOWLEDGE", ""):
        text += f"\n設計與繪圖慣例(參考)：\n{mod.KNOWLEDGE}\n"
    for i, (design, fails) in enumerate(history, 1):
        text += f"\n第 {i} 版設計：{design.model_dump_json()}\n未通過：{json.dumps(fails, ensure_ascii=False)}\n"
    if history:
        text += "請修正未通過項目，並避免破壞已通過項目。"
    return text


def run(domain, date, offline=False, rounds=5, llm=None):
    mod = DOMAINS[domain]
    problem = mod.make_problem(random.Random(f"{date.isoformat()}-{domain}"))
    history, attempts = [], []
    if not offline and llm is None:
        from llm import Gemini
        llm = Gemini()

    design = checks = metrics = None
    source = "內建基準解 (offline)"
    for i in range(1, (1 if offline else rounds) + 1):
        try:
            design = mod.baseline(problem) if offline else llm.design(prompt_for(mod, problem, history), mod.Design)
        except Exception as e:
            print(f"[{domain}] 第 {i} 輪失敗：{e}")
            continue
        checks, metrics = mod.evaluate(problem, design)
        fails = [f"{c.name}={c.value} (限制 {c.limit})；{c.hint}" for c in checks if not c.ok]
        attempts.append(len(fails))
        print(f"[{domain}] 第 {i} 輪：{len(fails)} 項未通過")
        if not offline:
            source = f"Gemini，第 {i} 輪"
        if not fails:
            break
        history = (history + [(design, fails)])[-2:]

    # Gemini 沒有解出時，附上基準解供對照，並明確標示
    if design is None or not passed(checks):
        fallback = mod.baseline(problem)
        fb_checks, fb_metrics = mod.evaluate(problem, fallback)
        if passed(fb_checks):
            design, checks, metrics = fallback, fb_checks, fb_metrics
            source = ("內建基準解 (Gemini 未能在回合限制內通過)" if attempts
                      else "內建基準解 (Gemini 呼叫失敗，本次未使用 AI)")

    comment = "（offline 模式不產生文字說明）"
    if not offline:
        try:
            comment = llm.text(
                "用繁體中文撰寫這份電力設計的『設計理由、取捨、風險、下一步』，400字內。"
                "只能引用下列數值，不可自行計算或新增數值；未通過項目必須明說。\n"
                + (getattr(mod, "KNOWLEDGE", "") + "\n")
                + json.dumps({"problem": problem, "design": design.model_dump(),
                              "checks": [vars(c) for c in checks]}, ensure_ascii=False))
        except Exception as e:
            comment = f"（文字說明產生失敗：{e}）"
    out, ok = write_report(mod, date, problem, design, checks, metrics, source, attempts, comment)
    return out, ok and bool(offline or attempts)


def write_report(mod, date, problem, design, checks, metrics, source, attempts, comment):
    ok = passed(checks)
    brief = {k: v for k, v in problem.items() if not k.endswith(("_table_mm2_A_R_X", "_pu", "pu_per_kWp"))}
    block = lambda o: "```json\n" + json.dumps(o, ensure_ascii=False, indent=2) + "\n```"
    md = [f"# {date} {mod.TITLE}設計", "",
          f"**結果：{'全部通過' if ok else '有項目未通過，不可採用'}**　｜　設計來源：{source}　｜　各輪未通過數：{attempts}",
          "", "## 題目", block(brief), "## 系統單線圖", f"![系統單線圖]({date}_{mod.KEY}_sld.svg)",
          "## 設計值", block(design.model_dump()), "## 驗算", "", "| 項目 | 計算值 | 限制 | 判定 |", "|---|---|---|---|"]
    md += [f"| {c.name} | {c.value:g} | {c.limit.replace('|', '/')} | {'通過' if c.ok else '**不通過**'} |" for c in checks]
    md += ["", "## 計算結果", block(metrics), "## 設計說明 (AI 撰寫)", comment, "",
           "> 練習與初步評估用。設備參數為典型假設值，不可直接作為施工或送審依據。"]
    out = ROOT / "reports" / f"{date}_{mod.KEY}.md"
    out.parent.mkdir(exist_ok=True)
    try:
        svg = out.with_name(f"{date}_{mod.KEY}_sld.svg")
        if hasattr(mod, "drawing"):  # 工程圖：同時輸出 DXF
            drawing = mod.drawing({**problem, "date": date.isoformat()}, design)
            svg.write_text(drawing.svg(), encoding="utf-8")
            drawing.save_dxf(svg.with_suffix(".dxf"))
        else:
            svg.write_text(mod.diagram(problem, design), encoding="utf-8")
    except Exception as e:  # 設計欄位異常時仍要保留驗算報告
        md[md.index("## 系統單線圖") + 1] = f"（單線圖產生失敗：{e}）"
    out.write_text("\n".join(md), encoding="utf-8")
    print(f"報告：{out}")
    return out, ok


def main():
    ap = argparse.ArgumentParser(description="每日電力系統設計 agent")
    ap.add_argument("--domain", choices=[*DOMAINS, "all"], help="預設依日期輪替")
    ap.add_argument("--date", type=dt.date.fromisoformat,
                    default=dt.datetime.now(ZoneInfo("Asia/Taipei")).date())
    ap.add_argument("--offline", action="store_true", help="不呼叫 API，用內建基準解")
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--topic", help="指定主題產生單線圖，例如 醫院、資料中心")
    a = ap.parse_args()
    if a.topic:
        import command
        path, fails = command.render(command.topic_spec(a.topic))
        command.report(path, fails)
        if fails:
            raise SystemExit("驗算有不通過項目，請看報告。")
        return
    keys = list(DOMAINS)
    todo = keys if a.domain == "all" else [a.domain or keys[a.date.toordinal() % len(keys)]]
    results = [run(key, a.date, a.offline, a.rounds)[1] for key in todo]
    if not all(results):
        raise SystemExit("有題目未通過或 Gemini 呼叫失敗，請看報告與上方訊息。")


if __name__ == "__main__":
    main()
