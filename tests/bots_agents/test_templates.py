"""The four request templates: what the files may contain, and each one built from sample fields."""

from __future__ import annotations

import ast
import json
import runpy
import sys
import types
from pathlib import Path

import pytest

from art98_crew import request_templates as rt
from tests.art98_names import ANIM_NAMES

ROOT = Path(__file__).resolve().parents[2]


IDS = ("notepad-says", "message-box", "calculator", "paint-doodle")


SAMPLES = {
    "notepad-says": {"text": "ship it", "backdrop": "navy"},
    "message-box": {
        "title": "Heads up",
        "message": "Save your work",
        "icon": "warning",
        "buttons": "yes-no",
    },  # fmt: skip
    "calculator": {"expression": "12+30"},
    "paint-doodle": {"shape": "heart", "colour": "red"},
}


LONGEST = {
    "notepad-says": {"text": "x" * 120, "backdrop": "olive"},
    "message-box": {"title": "t" * 40, "message": "m" * 120, "icon": "error", "buttons": "ok"},
    "calculator": {"expression": "999999*999999*999999*99"[:24]},
    "paint-doodle": {"shape": "smiley", "colour": "purple"},
}


ALLOWED_IMPORTS = {"art98.anim", "json", "pathlib", "__future__"}


BANNED_CALLS = {"eval", "exec", "compile", "__import__", "open", "getattr", "setattr", "input"}


BANNED_NAMES = {"os", "subprocess", "sys", "shutil", "socket", "importlib"}


BANNED_ATTRS = {"format", "format_map", "system", "popen", "write_text"}


PLAY_LIMIT_S = 20


def tree(template_id: str) -> ast.Module:
    return ast.parse((ROOT / "templates" / f"{template_id}.py").read_text(encoding="utf-8"))


def test_there_are_exactly_the_four_templates_and_no_other_file():
    names = sorted(p.name for p in (ROOT / "templates").iterdir())
    assert names == sorted(f"{i}.py" for i in IDS)
    assert tuple(rt.TEMPLATES) == IDS


def violations(module: ast.Module) -> list[str]:
    """Return what a template may not do: imports, evaluation, files, formatting, other paths."""
    found: list[str] = []
    for node in ast.walk(module):
        if isinstance(node, ast.Import):
            found += [f"import {a.name}" for a in node.names if a.name != "json"]
        elif isinstance(node, ast.ImportFrom):
            if node.module not in ALLOWED_IMPORTS or node.level:
                found.append(f"from {node.module} import")
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in BANNED_CALLS:
                found.append(f"call {func.id}")
            path_args = [ast.unparse(a) for a in node.args]
            if isinstance(func, ast.Name) and func.id == "Path" and path_args != ["__file__"]:
                found.append("Path of something but __file__")
            if (
                isinstance(func, ast.Attribute)
                and func.attr == "with_name"
                and path_args != ["'fields.json'"]
            ):
                found.append("with_name of something but fields.json")
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            found.append(f"name {node.id}")
        elif isinstance(node, ast.JoinedStr | ast.Mod):
            found.append("an f-string or % format")
        elif isinstance(node, ast.Attribute) and node.attr in BANNED_ATTRS:
            found.append(f"attribute {node.attr}")
    return found


@pytest.mark.parametrize("template_id", IDS)
def test_a_template_imports_evaluates_opens_and_formats_nothing_it_may_not(template_id):
    assert violations(tree(template_id)) == []


@pytest.mark.parametrize(
    "source",
    [
        "import os",
        "from art98 import anim",
        "__import__('os')",
        "open('/etc/passwd')",
        "Path(__file__).with_name('other.json')",
        "x = f'{FIELDS}'",
        "x = '{}'.format(FIELDS)",
    ],
)
def test_the_rules_catch_what_a_template_may_not_contain(source):
    assert violations(ast.parse(source)) != []


@pytest.mark.parametrize("template_id", IDS)
def test_every_name_a_template_takes_from_art98_is_in_the_pinned_list(template_id):
    taken = [
        alias.name
        for node in ast.walk(tree(template_id))
        if isinstance(node, ast.ImportFrom) and node.module == "art98.anim"
        for alias in node.names
    ]
    assert taken and "*" not in taken
    assert set(taken) <= set(ANIM_NAMES), set(taken) - set(ANIM_NAMES)


@pytest.mark.parametrize("template_id", IDS)
def test_a_colour_table_holds_only_multiples_of_eight(template_id):
    triples = [
        [e.value for e in node.elts]
        for node in ast.walk(tree(template_id))
        if isinstance(node, ast.Tuple) and len(node.elts) == 3
        and all(isinstance(e, ast.Constant) and isinstance(e.value, int) for e in node.elts)
    ]  # fmt: skip
    for triple in triples:
        assert all(v % 8 == 0 and 0 <= v <= 255 for v in triple), triple


@pytest.mark.parametrize("template_id", IDS)
def test_a_template_has_one_scene_class_with_a_desktop_object_and_no_retired_setting(template_id):
    classes = [n for n in tree(template_id).body if isinstance(n, ast.ClassDef)]
    assert len(classes) == 1
    assigned = {
        t.id: n.value
        for n in classes[0].body
        if isinstance(n, ast.Assign)
        for t in n.targets
        if isinstance(t, ast.Name)
    }
    assert ast.literal_eval(assigned["output_fps"]) == 24
    desktop = assigned["desktop"]
    assert isinstance(desktop, ast.Call) and ast.unparse(desktop.func) == "Desktop"
    assert "pointer_visible" not in assigned


class Prop:
    """Any prop: every attribute is a call that gives another prop."""

    def __init__(self, *args, **kwargs):
        self.args, self.kwargs = args, kwargs

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: Prop(*a, **k)


class Scene:
    clock = 0.0
    log: list

    def __init__(self):
        self.log = []

    def add(self, *props, **kwargs):
        self.log.append(("add", props))

    def play(self, *animations, **kwargs):
        self.clock += max((a.seconds() for a in animations), default=0.0)
        self.log.append(("play", animations))

    def pause(self, seconds=1.0):
        self.clock += seconds


class Animation(Prop):
    default = 0.0

    def seconds(self):
        return float(self.kwargs.get("run_time", self.default))


def fake_anim() -> types.ModuleType:
    module = types.ModuleType("art98.anim")
    durations = {"Click": 0.65, "Stroke": 2.0, "Close": 0.0, "Backdrop": 0.0}
    for name in ANIM_NAMES:
        if name == "Scene":
            module.Scene = Scene
        elif name in {"Notepad", "Paint", "Dialog", "Win"}:
            setattr(module, name, Prop)
        else:
            setattr(module, name, type(name, (Animation,), {"default": durations.get(name, 1.0)}))

    class TypeWithCursor(Animation):
        def seconds(self):
            return float(self.kwargs.get("run_time", len(self.args[1]) / 10))

    class TypeKeys(Animation):
        def seconds(self):
            return float(self.kwargs.get("run_time", 0.15 * len(self.args[0])))

    module.TypeWithCursor, module.TypeKeys = TypeWithCursor, TypeKeys
    return module


def build(template_id, fields, tmp_path, monkeypatch, embed=False):
    """Make the private copy, run it under the fake art98.anim and return the scene instance."""
    folder = tmp_path / "copy"
    folder.mkdir(exist_ok=True)
    (folder / "scene.py").write_bytes(rt.scene_text(template_id, fields, embed))
    if not embed:
        (folder / "fields.json").write_text(json.dumps(fields), encoding="utf-8")
    anim = fake_anim()
    package = types.ModuleType("art98")
    package.anim = anim
    monkeypatch.setitem(sys.modules, "art98", package)
    monkeypatch.setitem(sys.modules, "art98.anim", anim)
    names = runpy.run_path(str(folder / "scene.py"))
    scenes = [
        v for v in names.values() if isinstance(v, type) and issubclass(v, Scene) and v is not Scene
    ]
    assert len(scenes) == 1
    scene = scenes[0]()
    scene.construct()
    return scene, names


@pytest.mark.parametrize("template_id", IDS)
@pytest.mark.parametrize("sample", [SAMPLES, LONGEST], ids=["sample", "longest"])
def test_each_template_builds_from_sample_fields_and_stays_within_twenty_seconds(
    template_id, sample, tmp_path, monkeypatch
):
    fields = rt.validate(template_id, sample[template_id])
    scene, names = build(template_id, fields, tmp_path, monkeypatch)
    assert names["FIELDS"] == fields
    assert scene.log and 0 < scene.clock <= PLAY_LIMIT_S, scene.clock


@pytest.mark.parametrize("template_id", IDS)
def test_the_embedded_variant_for_a_render_server_reads_the_same_fields_without_a_file(
    template_id, tmp_path, monkeypatch
):
    fields = rt.validate(template_id, SAMPLES[template_id])
    _, names = build(template_id, fields, tmp_path, monkeypatch, embed=True)
    assert names["FIELDS"] == fields
    assert not (tmp_path / "copy" / "fields.json").exists()


def test_the_text_of_a_notepad_request_reaches_the_typing_animation_unchanged(
    tmp_path, monkeypatch
):
    scene, _ = build("notepad-says", rt.validate("notepad-says", SAMPLES["notepad-says"]),
                     tmp_path, monkeypatch)  # fmt: skip
    typed = [a for kind, group in scene.log if kind == "play" for a in group
             if type(a).__name__ == "TypeWithCursor"]  # fmt: skip
    assert [a.args[1] for a in typed] == ["ship it"]


def test_the_calculator_types_the_expression_and_equals(tmp_path, monkeypatch):
    scene, _ = build("calculator", {"expression": "12+30"}, tmp_path, monkeypatch)
    typed = [a for kind, group in scene.log if kind == "play" for a in group
             if type(a).__name__ == "TypeKeys"]  # fmt: skip
    assert [a.args[0] for a in typed] == ["12+30="]
