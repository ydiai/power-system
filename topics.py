"""指定主題 → 單線圖。沒有 API key 時使用的內建範本 (示範假設值)。"""
from domains.netspec import Spec


def _bus(i, name, v, dc=False):
    return dict(id=i, name=name, volt_v=v, dc=dc)


def _link(a, b, kind, name="", **kw):
    return dict(frm=a, to=b, kind=kind, name=name, **kw)


def _load(bus, name, kw, kind="load", starter=""):
    return dict(bus=bus, name=name, kw=kw, kind=kind, starter=starter)


def _grid(bus, name="台電受電"):
    return dict(bus=bus, kind="utility", name=name, fault_mva=500)


def _gen(bus, kva):
    return dict(bus=bus, kind="generator", name="柴油發電機", kva=kva)


def _bat(bus, ah):
    return dict(bus=bus, kind="battery", name="蓄電池組", ah=ah)


def hospital():
    return dict(
        buses=[_bus("H", "22.8kV SWGR", 22800), _bus("A", "380V BUS-A", 380), _bus("B", "380V BUS-B", 380),
               _bus("G", "EDG PANEL", 380), _bus("E", "緊急盤 EMDP", 380), _bus("U", "醫療 UPS 盤", 380),
               _bus("D", "DC 110V 盤", 110, True)],
        sources=[_grid("H"), _gen("G", 1000), _bat("D", 150)],
        links=[_link("H", "A", "transformer", "TR-1", kva=2000), _link("H", "B", "transformer", "TR-2", kva=2000),
               _link("A", "B", "tie", "母聯", normally_open=True), _link("A", "E", "ats"),
               _link("G", "E", "ats", normally_open=True), _link("E", "U", "ups", "UPS"),
               _link("E", "D", "charger", "充電器")],
        loads=[_load("A", "冰水主機", 350, "motor"), _load("A", "一般照明插座", 250),
               _load("B", "空調送排風", 180, "motor", "vfd"), _load("B", "一般動力", 220),
               _load("E", "消防泵", 110, "motor", "ms"), _load("E", "緊急電梯", 45, "motor", "vfd"),
               _load("E", "緊急照明", 60), _load("U", "手術室", 60), _load("U", "加護病房", 50),
               _load("D", "開關控制電源", 6)])


def datacenter():
    return dict(
        buses=[_bus("HA", "22.8kV BUS-A", 22800), _bus("HB", "22.8kV BUS-B", 22800),
               _bus("A", "380V BUS-A", 380), _bus("B", "380V BUS-B", 380), _bus("G", "EDG PANEL", 380),
               _bus("EA", "ATS 盤 A", 380), _bus("EB", "ATS 盤 B", 380),
               _bus("UA", "UPS 輸出盤 A", 380), _bus("UB", "UPS 輸出盤 B", 380)],
        sources=[_grid("HA", "台電 1 回"), _grid("HB", "台電 2 回"), _gen("G", 2500)],
        links=[_link("HA", "HB", "tie", "母聯", normally_open=True),
               _link("HA", "A", "transformer", "TR-A", kva=2000), _link("HB", "B", "transformer", "TR-B", kva=2000),
               _link("A", "EA", "ats"), _link("G", "EA", "ats", normally_open=True),
               _link("B", "EB", "ats"), _link("G", "EB", "ats", normally_open=True),
               _link("EA", "UA", "ups", "UPS-A", kva=800), _link("EB", "UB", "ups", "UPS-B", kva=800)],
        loads=[_load("EA", "機房空調 A", 300, "motor", "vfd"), _load("EB", "機房空調 B", 300, "motor", "vfd"),
               _load("UA", "IT 機櫃 A 路", 500), _load("UB", "IT 機櫃 B 路", 500)])


def factory():
    return dict(
        buses=[_bus("H", "22.8kV SWGR", 22800), _bus("M", "3.45kV SWGR", 3450), _bus("L", "380V MCC", 380),
               _bus("D", "DC 110V 盤", 110, True)],
        sources=[_grid("H"), _bat("D", 100)],
        links=[_link("H", "M", "transformer", "TR-1", kva=5000), _link("H", "L", "transformer", "TR-2", kva=2000),
               _link("L", "D", "charger", "充電器")],
        loads=[_load("M", "空壓機", 900, "motor"), _load("M", "製程泵", 700, "motor", "vfd"),
               _load("M", "集塵風車", 500, "motor", "vfd"), _load("L", "輸送帶", 90, "motor", "ms"),
               _load("L", "製程動力盤", 600), _load("L", "照明空調", 250),
               _load("L", "電容器組", 450, "capacitor"), _load("D", "開關控制電源", 5)])


def building():
    return dict(
        buses=[_bus("H", "22.8kV SWGR", 22800), _bus("L", "380V MDP", 380), _bus("G", "EDG PANEL", 380),
               _bus("E", "緊急盤 EMDP", 380), _bus("D", "DC 110V 盤", 110, True)],
        sources=[_grid("H"), _gen("G", 500), _bat("D", 100)],
        links=[_link("H", "L", "transformer", "TR-1", kva=2000), _link("L", "E", "ats"),
               _link("G", "E", "ats", normally_open=True), _link("E", "D", "charger", "充電器")],
        loads=[_load("L", "冰水主機", 450, "motor"), _load("L", "空調附屬設備", 200, "motor", "ms"),
               _load("L", "各樓層照明插座", 500), _load("E", "消防泵", 90, "motor", "ms"),
               _load("E", "電梯", 60, "motor", "vfd"), _load("E", "緊急照明", 40),
               _load("D", "開關控制電源", 4)])


TEMPLATES = {("醫院", "hospital"): hospital, ("資料中心", "機房", "data"): datacenter,
             ("工廠", "廠房", "factory"): factory, ("大樓", "商辦", "building"): building}
NAMES = "醫院、資料中心、工廠、商辦大樓"


def template(topic):
    """依關鍵字找內建範本；找不到回傳 None。"""
    for keys, make in TEMPLATES.items():
        if any(k in topic.lower() for k in keys):
            return Spec(title=f"{topic} 電力系統單線圖", assumptions=[
                "內建範本 (非 AI 依主題設計)，電壓、容量與負載皆為示範假設值"], **make())
    return None
