"""共用資料結構。所有工程數值由 Python 計算，LLM 只負責選定設計參數與撰寫說明。"""
from dataclasses import dataclass


@dataclass
class Check:
    name: str
    value: float
    limit: str
    ok: bool
    hint: str = ""


def check(name, value, ok, limit, hint=""):
    return Check(name, round(float(value), 4), limit, bool(ok), "" if ok else hint)


def passed(checks):
    return all(c.ok for c in checks)
