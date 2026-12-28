import datetime as dt
import math
import random
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from domains import DOMAINS, loadflow, protection  # noqa: E402
from domains.common import passed  # noqa: E402


def test_cct_matches_equal_area():
    s = loadflow.make_problem(random.Random(1))["stability"]
    x0, xl = s["Xd_transient_pu"] + s["Xt_pu"], s["X_each_line_pu"]
    pre, post, pm = s["E_pu"] / (x0 + xl / 2), s["E_pu"] / (x0 + xl), s["Pm_pu"]
    d0, dm = math.asin(pm / pre), math.pi - math.asin(pm / post)
    dc = math.acos((pm * (dm - d0) + post * math.cos(dm)) / post)  # 故障中 Pe=0
    t = math.sqrt(4 * s["H_s"] * (dc - d0) / (2 * math.pi * 60 * pm))
    assert abs(loadflow.critical_clearing_time(s) - t) < 0.003


def test_short_circuit_hand_calc():
    p = protection.make_problem(random.Random(2))
    kva, z = p["transformer_kVA"], p["transformer_pct_Z"] / 100
    infinite_bus = kva / (math.sqrt(3) * 380 * z)
    got = protection.short_circuit(p)["ik3_bus_ka"]
    assert 0.85 * infinite_bus < got < 1.1 * infinite_bus


def test_bad_design_fails():
    mod = DOMAINS["protection"]
    p = mod.make_problem(random.Random(3))
    d = mod.baseline(p).model_copy(update={"main_tms": 0.05, "main_short_time_delay_s": 0.05})
    assert not passed(mod.evaluate(p, d)[0])


def test_feedback_loop_with_fake_llm(tmp_path, monkeypatch):
    import agent
    monkeypatch.setattr(agent, "ROOT", tmp_path)
    date = dt.date(2026, 12, 28)
    mod = DOMAINS["distribution"]
    good = mod.baseline(mod.make_problem(random.Random(f"{date}-distribution")))
    answers = [good.model_copy(update={"capacitor_kvar": 0}), good]

    class Fake:
        def design(self, prompt, schema):
            return answers.pop(0)

        def text(self, prompt):
            return "說明"

    out, ok = agent.run("distribution", date, llm=Fake())
    assert ok and "第 2 輪" in out.read_text(encoding="utf-8")


def test_single_line_diagrams_are_valid_svg():
    for mod in DOMAINS.values():
        for seed in range(5):
            p = mod.make_problem(random.Random(seed))
            root = ET.fromstring(mod.diagram(p, mod.baseline(p)))
            assert root.tag.endswith("svg")


def test_substation_fault_current_and_dxf(tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    mod = DOMAINS["substation"]
    p = mod.make_problem(random.Random(7))
    d = mod.baseline(p)
    checks, metrics = mod.evaluate(p, d)
    assert passed(checks)
    zs = 161 / (math.sqrt(3) * p["ik_max_ka"])  # ohm @161kV
    z_tr = 0.1 * 161**2 / d.transformer_mva_onan
    hand = 161 / (math.sqrt(3) * (zs + z_tr)) * (161 / 22)
    assert abs(metrics["Ik_22kV_kA"] - hand) < 0.02
    out = tmp_path / "s.dxf"
    mod.drawing(p, d).save_dxf(out)
    assert not ezdxf.readfile(out).audit().errors


def test_swgr22_baseline_passes_and_dxf(tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    mod = DOMAINS["swgr22"]
    for seed in range(200):
        p = mod.make_problem(random.Random(seed))
        d = mod.baseline(p)
        checks, _ = mod.evaluate(p, d)
        assert passed(checks), (seed, [c for c in checks if not passed([c])])
    out = tmp_path / "s.dxf"
    mod.drawing(p, d).save_dxf(out)
    assert not ezdxf.readfile(out).audit().errors
    weak = d.model_copy(update={"breaking_ka": 1.0})
    assert not passed(mod.evaluate(p, weak)[0])
