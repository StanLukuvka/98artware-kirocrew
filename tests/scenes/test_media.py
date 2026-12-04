"""Media listings (scenes, states, recordings, screenshots) and the history file."""

from __future__ import annotations

import json
import os
import threading

import pytest

from art98_crew import history, media, paths, scenes
from art98_crew.errors import ToolError
from tests.git_env import requires_git


def work(tmp_path):
    folder = tmp_path / "work"
    folder.mkdir(exist_ok=True)
    return folder


@requires_git
def test_the_scene_listing_marks_committed_untracked_and_edited_files(tmp_path, default_cfg):
    cfg, cwd = default_cfg, work(tmp_path)
    saved = scenes.save(cwd, cfg, "intro.py", "class A(Scene):\n    pass\n", "x")
    from art98_crew import repo

    ctx = repo.resolve(cwd, cfg)
    (ctx.worktree / "scenes" / "wip.py").write_text("y = 1\n")
    (ctx.worktree / "scenes" / "bad.py").write_text("y = (\n")
    out = media.list_kind("scenes", cwd, cfg)
    by_name = {f["name"]: f for f in out["files"]}
    assert by_name["intro.py"]["committed"] is True
    assert by_name["intro.py"]["last_commit"] == saved["short"]
    assert by_name["intro.py"]["scenes"] == ["A"]
    assert by_name["wip.py"]["committed"] is False and by_name["wip.py"]["last_commit"] is None
    assert by_name["bad.py"]["syntax_error"] is True
    assert by_name["hello.py"]["committed"] is True
    (ctx.worktree / "scenes" / "intro.py").write_text("class A(Scene): pass\n# edited\n")
    again = {f["name"]: f for f in media.list_kind("scenes", cwd, cfg)["files"]}
    assert again["intro.py"]["committed"] is False
    assert out["branch"] == "main" and out["worktree"] == "main"


@requires_git
def test_listing_scenes_before_any_repo_exists_is_empty_and_makes_nothing(tmp_path, default_cfg):
    out = media.list_kind("scenes", work(tmp_path), default_cfg)
    assert out["files"] == [] and "note" in out
    assert not (tmp_path / "root").exists()


@requires_git
def test_states_are_listed_from_the_repo(tmp_path, default_cfg):
    cfg, cwd = default_cfg, work(tmp_path)
    scenes.save(cwd, cfg, "a.py", "x = 1\n")
    assert [f["name"] for f in media.list_kind("states", cwd, cfg)["files"]] == ["clean.json"]


def test_recordings_carry_commit_branch_and_scene_from_the_sidecar(default_cfg):
    folder = paths.recordings_dir() / "0123456789ab"
    folder.mkdir()
    (folder / "intro_Hello.mp4").write_bytes(b"v")
    (folder / "intro_Hello.mp4.json").write_text(
        json.dumps(
            {
                "commit": "0123456789ab" + "0" * 28,
                "branch": "main",
                "scene": "Hello",
                "scene_file": "intro.py",
            }
        )
    )
    (folder / "plain.gif").write_bytes(b"g")
    out = media.list_kind("recordings", None, default_cfg)
    by_name = {f["name"]: f for f in out["files"]}
    row = by_name["0123456789ab/intro_Hello.mp4"]
    assert (row["branch"], row["scene"], row["scene_file"]) == ("main", "Hello", "intro.py")
    assert row["commit"].startswith("0123456789ab")
    assert by_name["0123456789ab/plain.gif"]["commit"] is None
    filtered = media.list_kind("recordings", None, default_cfg, scene="Hello")["files"]
    assert [f["name"] for f in filtered] == ["0123456789ab/intro_Hello.mp4"]
    assert media.list_kind("recordings", None, default_cfg, branch="take/x")["files"] == []
    assert len(media.list_kind("recordings", None, default_cfg, commit="0123456")["files"]) == 1


def test_screenshots_are_listed_and_an_unknown_kind_is_refused(default_cfg):
    (paths.screenshots_dir() / "a.png").write_bytes(b"p")
    assert [f["name"] for f in media.list_kind("screenshots", None, default_cfg)["files"]] == [
        "a.png"
    ]
    with pytest.raises(ToolError) as caught:
        media.list_kind("secrets", None, default_cfg)
    assert caught.value.code == "bad_arguments"


def entry(commit, scene="a.py", branch="main", **kw):
    return {
        "commit": commit,
        "scene_file": scene,
        "scene": "A",
        "branch": branch,
        "project": "p-1",
        "ok": True,
        "source": "tool",
        **kw,
    }


def test_history_returns_newest_first_and_skips_a_corrupt_line(data):
    history.log(entry("a" * 40))
    with open(history.history_file(), "a") as handle:
        handle.write("{not json\n\n[1,2]\n")
    history.log(entry("b" * 40, branch="take/x"))
    rows = history.recent(10)
    assert [r["commit"][0] for r in rows] == ["b", "a"]
    assert history.recent(1)[0]["commit"][0] == "b"
    assert [r["commit"][0] for r in history.recent(10, {"branch": "take/x"})] == ["b"]
    assert [r["commit"][0] for r in history.recent(10, {"commit": "aaaa"})] == ["a"]
    assert history.recent(10, {"scene": "a"})[0]["scene_file"] == "a.py"
    assert history.recent(10, {"scene": "zzz"}) == []


def test_history_by_commit_returns_the_renders_of_each_commit(data):
    history.log(entry("a" * 40, recording="x/1.mp4"))
    history.log(entry("a" * 40, recording="x/2.mp4"))
    history.log(entry("c" * 40, project="p-2"))
    out = history.by_commit("p-1", ["a" * 12, "b" * 12, "c" * 40])
    assert [r["recording"] for r in out["a" * 12]] == ["x/2.mp4", "x/1.mp4"]
    assert out["b" * 12] == [] and out["c" * 40] == []
    assert history.by_commit(None, ["c" * 12])["c" * 12][0]["project"] == "p-2"


def test_a_long_message_is_cut_and_a_line_is_one_json_object(data):
    history.log(entry("a" * 40, message="m" * 500))
    lines = history.history_file().read_text().splitlines()
    assert len(lines) == 1 and len(json.loads(lines[0])["message"]) == 300
    assert history.history_file().stat().st_mode & 0o077 == 0


def test_eight_threads_appending_never_interleave_a_line(data):
    def work(n):
        for i in range(25):
            history.log(entry(f"{n:x}" * 40, message=f"{n}-{i}" + "x" * 200))

    threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    lines = history.history_file().read_text().splitlines()
    assert len(lines) == 200
    assert all(json.loads(line)["message"] for line in lines)
    assert os.path.getsize(history.history_file()) > 0


def test_listing_gives_newest_first_with_ref_names(data):
    older = paths.recordings_dir() / "0123456789ab"
    older.mkdir()
    (older / "a.mp4").write_bytes(b"1")
    (older / "a.mp4.json").write_text("{}")
    (older / "a.gif").write_bytes(b"22")
    os.utime(older / "a.mp4", (1000, 1000))
    os.utime(older / "a.gif", (2000, 2000))
    names = [e["name"] for e in paths.listing("recordings")]
    assert names == ["0123456789ab/a.gif", "0123456789ab/a.mp4"]
    assert paths.listing("recordings")[0]["bytes"] == 2
    assert paths.listing("screenshots") == []


def test_resolve_recording_finds_a_file_and_says_not_found_for_a_missing_one(data):
    folder = paths.recordings_dir() / "combined"
    folder.mkdir()
    (folder / "x.mp4").write_bytes(b"v")
    assert paths.resolve_recording("combined/x.mp4") == folder / "x.mp4"
    with pytest.raises(ToolError) as caught:
        paths.resolve_recording("combined/y.mp4")
    assert caught.value.code == "not_found"
