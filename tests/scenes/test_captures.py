"""Section captures: a helper or class-attribute change makes a capture stale."""

from __future__ import annotations

import pytest

from art98_crew import captures, repo, scenes
from art98_crew.errors import ToolError
from tests.git_env import requires_git

pytestmark = requires_git


SCENE = """import helper


class A(Scene):
    desktop = "blank"

    def construct(self):
        self.section("a", self.a)

    def a(self):
        pass
"""


@pytest.fixture
def worktree(tmp_path, default_cfg):
    cfg = default_cfg
    cwd = tmp_path / "work"
    cwd.mkdir()
    scenes.save(cwd, cfg, "helper.py", "X = 1\n")
    scenes.save(cwd, cfg, "intro.py", SCENE)
    return repo.resolve(cwd, cfg).worktree


def edit(worktree, name, text):
    (worktree / "scenes" / name).write_text(text)


def test_a_section_without_a_full_render_says_no_capture(worktree):
    with pytest.raises(ToolError) as caught:
        captures.check(worktree, "intro.py", None)
    assert caught.value.code == "no_capture" and "whole scene" in caught.value.message
    assert "no_capture" not in caught.value.message and "Ask the owner" in caught.value.message


def test_after_a_full_render_a_section_may_run(worktree):
    captures.record(worktree, "intro.py", None, "c" * 40)
    captures.check(worktree, "intro.py", None)
    captures.check(worktree, "intro.py", "A")


def test_a_changed_helper_makes_the_capture_stale(worktree):
    captures.record(worktree, "intro.py", None, "c" * 40)
    edit(worktree, "helper.py", "X = 2\n")
    with pytest.raises(ToolError) as caught:
        captures.check(worktree, "intro.py", None)
    assert caught.value.code == "stale_capture"
    message = caught.value.message
    assert "a helper file or a class setting of this scene changed" in message
    assert "stale_capture" not in message  # the code is its own field, not part of the sentence
    assert "Ask the owner before you run one" in message


def test_a_changed_class_attribute_makes_the_capture_stale(worktree):
    captures.record(worktree, "intro.py", None, "c" * 40)
    edit(worktree, "intro.py", SCENE.replace('"blank"', '"stock"'))
    with pytest.raises(ToolError) as caught:
        captures.check(worktree, "intro.py", None)
    assert caught.value.code == "stale_capture"


def test_a_changed_section_method_is_left_for_art98_to_judge(worktree):
    captures.record(worktree, "intro.py", None, "c" * 40)
    edit(worktree, "intro.py", SCENE.replace("        pass\n", "        self.pause(1)\n", 2))
    captures.check(worktree, "intro.py", None)


def test_the_record_belongs_to_one_checkout_and_one_scene_file(worktree, default_cfg):
    captures.record(worktree, "intro.py", None, "c" * 40)
    scenes_cfg = default_cfg
    repo.start_take(repo.resolve(None, scenes_cfg), "other", None)
    scenes.save(None, scenes_cfg, "helper.py", "X = 1\n", take="other")
    scenes.save(None, scenes_cfg, "intro.py", SCENE, take="other")
    other_tree = repo.resolve(None, scenes_cfg, take="other").worktree
    assert other_tree != worktree
    with pytest.raises(ToolError) as caught:
        captures.check(other_tree, "intro.py", None)
    assert caught.value.code == "no_capture"
