import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import command  # noqa: E402
from domains.netspec import Spec, analyze, validate  # noqa: E402


def demo():
    return Spec.model_validate_json((ROOT / "examples" / "demo.json").read_text(encoding="utf-8"))


def test_demo_renders_with_valid_dxf(tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    path, fails = command.render(demo(), tmp_path, "t")
    assert not fails
    assert not ezdxf.readfile(f"{path}.dxf").audit().errors


def test_undersized_transformer_and_generator_fail():
    s = demo()
    next(k for k in s.links if k.name == "TR-1").kva = 300
    next(x for x in s.sources if x.kind == "generator").kva = 100
    bad = [c.name for c in analyze(s)["checks"] if not c.ok]
    assert any("TR-1" in n for n in bad) and any("柴油" in n for n in bad)


def test_bad_topology_is_rejected_and_fed_back(tmp_path):
    broken = demo()
    broken.links = [k for k in broken.links if k.to != "ADP"]
    assert any("ADP" in e for e in validate(broken))

    class Fake:
        prompts = []

        def design(self, prompt, schema):
            self.prompts.append(prompt)
            return broken if len(self.prompts) == 1 else demo()

    llm = Fake()
    assert not validate(command.build_spec("畫圖", llm))
    assert "沒有任何電源" in llm.prompts[1]


def test_random_radial_systems_render(tmp_path):
    for seed in range(60):
        rng = random.Random(seed)
        buses = [{"id": "b0", "name": "B0", "volt_v": 22800}]
        links, loads = [], []
        for i in range(1, rng.randint(2, 9)):
            parent = rng.choice(buses)
            same = rng.random() < 0.5
            buses.append({"id": f"b{i}", "name": f"B{i}", "volt_v": parent["volt_v"] if same else parent["volt_v"] / 2})
            links.append({"frm": parent["id"], "to": f"b{i}", "kind": "feeder" if same else "transformer"})
            loads.append({"bus": f"b{i}", "name": "L", "kw": rng.randint(5, 300), "kind": rng.choice(["load", "motor"])})
        s = Spec(title="t", buses=buses, links=links, loads=loads,
                 sources=[{"bus": "b0", "kind": "utility", "name": "U"}])
        assert not validate(s), seed
        command.render(s, tmp_path, "r")


def test_plant_example_has_protection_and_ngr(tmp_path):
    ezdxf = pytest.importorskip("ezdxf")
    s = Spec.model_validate_json((ROOT / "examples" / "plant.json").read_text(encoding="utf-8"))
    path, fails = command.render(s, tmp_path, "p")
    assert not fails, fails
    svg = Path(f"{path}.svg").read_text(encoding="utf-8")
    for tag in ("NGR 100A", "19.9 OHM", "65.8 OHM", "87G", "87T", "ZCT", "VFD", "MOF", "LT/ST/GF"):
        assert tag in svg, tag
    assert not ezdxf.readfile(f"{path}.dxf").audit().errors


def test_topic_templates_and_llm_path(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    for name in ("醫院", "資料中心", "工廠", "商辦大樓"):
        path, fails = command.render(command.topic_spec(name), tmp_path, name)
        assert not fails, (name, [c.name for c in fails])
    with pytest.raises(SystemExit):
        command.topic_spec("遊樂園")

    class Fake:
        def design(self, prompt, schema):
            assert "遊樂園" in prompt
            return demo()

    assert command.topic_spec("遊樂園", Fake()).buses
