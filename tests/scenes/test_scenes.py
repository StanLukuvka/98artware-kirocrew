"""Scene files: names, the read of the source, digests, the save flow and where a save lands."""

from __future__ import annotations

from pathlib import Path

import pytest

from art98_crew import gitcmd, paths, projects, scenes, tools
from art98_crew.config import Config
from art98_crew.errors import ToolError
from tests.git_env import count_commits, git, requires_git

HELLO = """from art98.anim import *


class Hello(Scene):
    desktop = "blank"

    def construct(self):
        self.section("write", self.write)
        self.section("close", self.close)

    def write(self):
        pass

    def close(self):
        pass
"""


def test_classes_are_found_through_an_alias_base():
    info = scenes.scene_info(
        "class B(Scene):\n    pass\n\nclass C(B):\n    pass\n\nclass D:\n    pass\n"
    )
    assert info["scenes"] == ["B", "C"]
    assert "note" not in info


def test_a_dotted_scene_base_is_found():
    assert scenes.scene_info("import x\n\nclass A(x.Scene):\n    pass\n")["scenes"] == ["A"]


def test_a_file_with_no_scene_class_is_a_helper_and_says_so():
    info = scenes.scene_info("def helper():\n    return 1\n")
    assert info["scenes"] == [] and "helper module" in info["note"]


def test_sections_come_from_the_first_argument_of_section_calls():
    assert scenes.scene_info(HELLO)["sections"] == ["write", "close"]


def test_a_syntax_error_names_the_line():
    with pytest.raises(ToolError) as caught:
        scenes.scene_info("x = 1\ny = (\n", "bad.py")
    assert caught.value.code == "syntax_error"
    assert "line" in caught.value.message and caught.value.extra["line"] >= 2


@pytest.mark.parametrize(
    "name",
    [
        "random.py",
        "art98.py",
        "helpers.py",
        "../x.py",
        "a b.py",
        "x.txt",
    ],
)
def test_a_name_that_shadows_a_module_or_is_unsafe_is_refused(name):
    with pytest.raises(ToolError):
        scenes.check_name(name)


def test_a_good_scene_name_passes():
    assert scenes.check_name("intro-2_a.py") == "intro-2_a.py"


def digest_files(tmp_path, files, name="a.py"):
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return scenes.collect(scenes.working_tree_reader(tmp_path), name)


def test_the_digest_changes_when_an_imported_module_changes_and_not_for_an_unrelated_file(tmp_path):
    base = {
        "scenes/a.py": "import util\nclass A(Scene): pass\n",
        "scenes/util.py": "X = 1\n",
        "scenes/other.py": "Y = 1\n",
    }
    first = digest_files(tmp_path, base)
    assert sorted(first) == ["scenes/a.py", "scenes/util.py"]
    d1 = scenes.digest(first)
    (tmp_path / "scenes/other.py").write_text("Y = 2\n")
    assert scenes.digest(scenes.collect(scenes.working_tree_reader(tmp_path), "a.py")) == d1
    (tmp_path / "scenes/util.py").write_text("X = 2\n")
    assert scenes.digest(scenes.collect(scenes.working_tree_reader(tmp_path), "a.py")) != d1


def test_imports_are_followed_through_packages_relative_imports_and_chains(tmp_path):
    files = {
        "scenes/a.py": "from pkg import mod\nfrom . import chain\nclass A(Scene): pass\n",
        "scenes/pkg/__init__.py": "",
        "scenes/pkg/mod.py": "import deep\n",
        "scenes/deep.py": "Z = 1\n",
        "scenes/chain.py": "import colour\n",
        "scenes/colour.py": "C = 1\n",
        "scenes/unused.py": "U = 1\n",
    }
    got = digest_files(tmp_path, files)
    assert sorted(got) == [
        "scenes/a.py", "scenes/chain.py", "scenes/colour.py", "scenes/deep.py",
        "scenes/pkg/__init__.py", "scenes/pkg/mod.py",
    ]  # fmt: skip


def test_the_helpers_digest_ignores_the_scene_itself(tmp_path):
    files = digest_files(
        tmp_path, {"scenes/a.py": "import u\nclass A(Scene): pass\n", "scenes/u.py": "X = 1\n"}
    )
    before = scenes.helpers_digest(files, "a.py")
    (tmp_path / "scenes/a.py").write_text("import u\nclass A(Scene):\n    pass\n# edit\n")
    after = scenes.collect(scenes.working_tree_reader(tmp_path), "a.py")
    assert scenes.helpers_digest(after, "a.py") == before
    assert scenes.digest(after) != scenes.digest(files)


def test_collect_says_not_found_for_a_missing_scene(tmp_path):
    with pytest.raises(ToolError) as caught:
        scenes.collect(scenes.working_tree_reader(tmp_path), "none.py")
    assert caught.value.code == "not_found"


def test_class_level_digest_ignores_a_method_body_and_sees_a_changed_desktop():
    base = 'class A(Scene):\n    desktop = "blank"\n    def construct(self):\n        pass\n'
    body = (
        'class A(Scene):\n    desktop = "blank"\n    def construct(self):\n        self.pause(1)\n'
    )
    attr = 'class A(Scene):\n    desktop = "stock"\n    def construct(self):\n        pass\n'
    assert scenes.class_level_digest(base, "A") == scenes.class_level_digest(body, "A")
    assert scenes.class_level_digest(base, "A") != scenes.class_level_digest(attr, "A")
    assert scenes.class_level_digest(base) == scenes.class_level_digest(base, "A")


@requires_git
def test_the_digest_is_the_same_from_a_working_tree_and_from_git_show(new_repo):

    files = {"scenes/a.py": "import u\nclass A(Scene): pass\n", "scenes/u.py": "X = 1\n"}
    repo_dir = new_repo("r", files)
    from_tree = scenes.collect(scenes.working_tree_reader(repo_dir), "a.py")
    from_rev = scenes.collect(scenes.revision_reader(repo_dir, "HEAD"), "a.py")
    assert scenes.digest(from_tree) == scenes.digest(from_rev)
    assert from_tree == from_rev


def cfg_for(tmp_path):
    return Config()


def work(tmp_path):
    folder = tmp_path / "work"
    folder.mkdir(exist_ok=True)
    return folder


@requires_git
def test_a_save_answers_with_the_commit_take_classes_and_sections(tmp_path):
    out = scenes.save(work(tmp_path), cfg_for(tmp_path), "intro.py", HELLO, "first")
    assert out["committed"] and out["saved"] == "scenes/intro.py"
    assert out["scenes"] == ["Hello"] and out["sections"] == ["write", "close"]
    assert out["branch"] == "main" and out["worktree"] == "main" and out["project"].startswith("p-")
    assert len(out["short"]) == 7 and out["commit"].startswith(out["short"])
    top = gitcmd.toplevel_and_common_dir(paths.scenes_repo_dir())[0]
    assert git(top, "log", "-1", "--format=%s").strip() == "scene intro: first"
    assert count_commits(top) == 2


@requires_git
def test_saving_the_same_text_again_makes_no_commit(tmp_path):
    scenes.save(work(tmp_path), cfg_for(tmp_path), "intro.py", HELLO)
    out = scenes.save(work(tmp_path), cfg_for(tmp_path), "intro.py", HELLO)
    assert out["committed"] is False and out["note"] == "unchanged"


@requires_git
def test_a_file_without_a_scene_class_is_saved_with_a_helper_note(tmp_path):
    out = scenes.save(work(tmp_path), cfg_for(tmp_path), "util.py", "X = 1\n")
    assert out["scenes"] == [] and "helper module" in out["note"]


@requires_git
def test_a_bad_save_is_refused_before_any_repo_is_made(tmp_path):
    cfg = cfg_for(tmp_path)
    cases = [
        ("random.py", "x = 1\n", "bad_arguments"),
        ("a.py", "x = (\n", "syntax_error"),
        ("a.py", "x = 1\n" + "#" * (256 * 1024), "too_large"),
        ("a.py", 5, "bad_arguments"),
        ("a.py", "x = 1\0", "bad_arguments"),
    ]
    for name, source, code in cases:
        with pytest.raises(ToolError) as caught:
            scenes.save(work(tmp_path), cfg, name, source)
        assert caught.value.code == code
    assert not (tmp_path / "root").exists()


@requires_git
def test_a_save_on_the_wrong_branch_does_nothing(tmp_path):
    scenes.save(work(tmp_path), cfg_for(tmp_path), "a.py", "x = 1\n")
    with pytest.raises(ToolError) as caught:
        scenes.save(work(tmp_path), cfg_for(tmp_path), "b.py", "x = 1\n", branch="take/x")
    assert caught.value.code == "wrong_branch"


ROOT = Path(__file__).resolve().parents[2]


SCENE = "class A(Scene):\n    def construct(self):\n        pass\n"


def call(tc, name, args=None):
    return tools.call(name, args or {}, tc)[0]


def chat_folder(tmp_path: Path, name: str) -> Path:
    folder = tmp_path / name
    folder.mkdir(parents=True)
    return folder


@requires_git
def test_the_directors_save_lands_in_the_repo_the_page_shows_whatever_the_chat_folder(
    served, tmp_path, fake_context
):
    first = fake_context(chat_folder(tmp_path, "earlier-chat"))
    earlier = call(first, "art98_save_scene", {"name": "old.py", "source": SCENE})
    assert earlier["ok"] and projects.by_id(earlier["project"]).by == "app"
    listing = served.gateway.get("/projects").json()
    assert listing["default"] == earlier["project"]
    assert [p["id"] for p in listing["projects"]] == [earlier["project"]]
    assert served.gateway.post("/projects").status == 404  # no New scenes repo route
    owner_path = projects.by_id(earlier["project"]).path
    assert owner_path == paths.scenes_repo_dir().resolve()

    saved = call(fake_context(chat_folder(tmp_path, "new-chat")), "art98_save_scene",
                 {"name": "haunted.py", "source": SCENE, "message": "first"})  # fmt: skip
    assert saved["ok"] and saved["committed"] is True and saved["project"] == earlier["project"]
    assert git(owner_path, "log", "--format=%s", "-1").strip() == "scene haunted: first"
    assert gitcmd.head(owner_path) == saved["commit"]
    assert [p.name for p in paths.data_dir().iterdir() if (p / ".git").exists()] == ["scenes"]


@requires_git
def test_a_save_says_where_it_went_and_a_take_never_moves_main(served, tmp_path, fake_context):
    tc = fake_context(chat_folder(tmp_path, "chat"))
    on_main = call(tc, "art98_save_scene", {"name": "a.py", "source": SCENE})
    assert on_main["committed_to"] == "main" and "note" not in on_main
    made = call(tc, "art98_new_take", {"take": "flying"})
    assert made["branch"] == "take/flying" and made["take"] == "flying" and "note" not in made
    edit = call(tc, "art98_save_scene", {"name": "a.py", "source": SCENE + "# edit\n",
                                         "take": "flying"})  # fmt: skip
    assert edit["committed_to"] == "flying" and edit["take"] == "flying"
    assert "branch" not in edit.get("note", "") and "switch" not in edit.get("note", "")
    after = call(tc, "art98_save_scene", {"name": "a.py", "source": SCENE + "# on main\n"})
    assert after["committed_to"] == "main" and "note" not in after
    assert gitcmd.branch(projects.by_id(after["project"]).path) == "main"
