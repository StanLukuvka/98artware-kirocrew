"""Bare names, recording refs and the data folder order."""

from __future__ import annotations

import pytest

from art98_crew import paths
from art98_crew.errors import ToolError

BAD_NAMES = [
    "..",
    "a/b.py",
    "a\\b.py",
    ".hidden.py",
    "a\x00b.py",
    "a" * 200 + ".py",
    "x.txt",
    "",
    ".py",
    "../x.py",
    "x.PY",
    None,
]


@pytest.mark.parametrize("name", BAD_NAMES)
def test_a_bad_scene_name_is_refused(name):
    with pytest.raises(ToolError) as caught:
        paths.check_name("scene", name)
    assert caught.value.code == "bad_arguments"


def test_good_names_pass_for_each_kind():
    assert paths.check_name("scene", "intro_2.py") == "intro_2.py"
    assert paths.check_name("state", "clean.json") == "clean.json"
    assert paths.check_name("screenshot", "shot 1.png") == "shot 1.png"
    assert paths.check_name("scene", "a" * 77 + ".py") == "a" * 77 + ".py"


def test_a_name_with_the_wrong_suffix_for_its_kind_is_refused():
    with pytest.raises(ToolError):
        paths.check_name("state", "clean.py")
    with pytest.raises(ToolError):
        paths.check_name("screenshot", "x.json")


@pytest.mark.parametrize(
    "ref",
    [
        "0123456789ab/x.mp4",
        "0123456789ab/x.gif",
        "combined/x.mp4",
        "requests/x.gif",
    ],
)
def test_a_good_recording_ref_is_split_in_two(ref):
    assert "/".join(paths.check_recording_ref(ref)) == ref


@pytest.mark.parametrize(
    "ref",
    [
        "0123456789AB/x.mp4",
        "0123456789a/x.mp4",
        "../x.mp4",
        "combined/../x.mp4",
        "other/x.mp4",
        "combined/x.txt",
        "x.mp4",
        "",
        None,
    ],
)
def test_a_bad_recording_ref_is_refused(ref):
    with pytest.raises(ToolError):
        paths.check_recording_ref(ref)


def test_data_dir_prefers_the_app_variable_then_crew_home_then_the_launcher(monkeypatch, tmp_path):
    monkeypatch.setenv("ART98_APP_DATA", str(tmp_path / "one"))
    monkeypatch.setenv("KIROCREW_HOME", str(tmp_path / "home"))
    assert paths.data_dir() == tmp_path / "one"
    monkeypatch.delenv("ART98_APP_DATA")
    assert paths.data_dir() == tmp_path / "home" / "apps" / "art98" / "data"
    monkeypatch.delenv("KIROCREW_HOME")
    launcher = tmp_path / "apps" / "art98" / "mcp_server" / "server.py"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("")
    assert paths.data_dir(str(launcher)) == launcher.resolve().parents[1] / "data"


def test_data_dir_never_guesses_when_nothing_matches(monkeypatch, tmp_path):
    monkeypatch.delenv("ART98_APP_DATA")
    other = tmp_path / "elsewhere" / "mcp_server" / "server.py"
    other.parent.mkdir(parents=True)
    other.write_text("")
    with pytest.raises(ToolError) as caught:
        paths.data_dir(str(other))
    assert caught.value.code == "no_data_dir"
    assert "ART98_APP_DATA" in caught.value.message
