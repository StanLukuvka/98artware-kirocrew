"""The backend's read routes, with a real server and temporary scenes repositories."""

from __future__ import annotations

import time
from pathlib import Path
from urllib.parse import quote

import pytest

from art98_crew import (
    approvals,
    config,
    gitcmd,
    history,
    paths,
)
from tests.gateway import SCENE as SRC
from tests.git_env import git, requires_git

pytestmark = requires_git


TOKEN = "vm-token-1234567890-abcdef"


def recording(folder: str, name: str, data: bytes = b"x" * 100) -> Path:
    target = paths.recordings_dir() / folder
    target.mkdir(parents=True, exist_ok=True)
    (target / name).write_bytes(data)
    return target / name


@pytest.mark.parametrize(
    "target",
    [
        "/media/recordings/%2e%2e/a.mp4",
        "/media/recordings/abcdef012345/%2e%2e%2fa.mp4",
        "/media/recordings/abcdef012345/a%2fb.mp4",
        "/scenes/.hidden.py",
        "/media/videos",
        "/../status",
    ],
)
def test_a_dotted_slashed_hidden_or_unknown_path_is_404(served, project, target):
    assert served.gateway.get(target).status == 404


def test_a_recording_ref_with_a_bad_folder_is_404_and_a_valid_one_serves(served):
    recording("abcdef012345", "a.mp4")
    assert served.gateway.get("/media/recordings/ABCDEF012345/a.mp4").status == 404
    assert served.gateway.get("/media/recordings/abcdef01234/a.mp4").status == 404
    good = served.gateway.get("/media/recordings/abcdef012345/a.mp4")
    assert good.status == 200 and good.data == b"x" * 100
    assert good.headers["Content-Type"] == "video/mp4"
    assert served.gateway.get("/media/recordings/abcdef012345/missing.mp4").status == 404
    assert served.gateway.get("/media/recordings/abcdef012345/a.txt").status == 404


def test_combined_and_request_recordings_serve_from_their_fixed_folders(served):
    recording("combined", "joined.mp4", b"abc")
    recording("requests", "r.gif", b"GIF89a")
    assert served.gateway.get("/media/combined/joined.mp4").data == b"abc"
    assert served.gateway.get("/media/requests/r.gif").headers["Content-Type"] == "image/gif"


def test_a_project_that_is_a_path_or_unknown_is_404_and_nothing_is_read(
    served, project, monkeypatch
):
    def refuse(*args, **kwargs):
        raise AssertionError("git must not run")

    monkeypatch.setattr(gitcmd, "run", refuse)
    for value in ("/etc", "../x", "p-00000000", "p-zzzzzzzz", quote("/tmp/x")):
        for route in (
            "/scenes",
            "/git/log",
            "/git/branches",
            "/git/status",
            "/git/takes",
            "/git/diff",
            "/history",
        ):
            reply = served.gateway.get(f"{route}?project={value}")
            assert reply.status == 404, (route, value)


def test_the_first_page_load_makes_the_repository_and_the_git_routes_then_answer(served):
    assert not paths.scenes_repo_dir().exists()
    listed = served.gateway.get("/scenes").json()
    assert [row["name"] for row in listed["scenes"]] == ["hello.py"]
    assert served.gateway.get("/git/log").status == 200
    (row,) = served.gateway.get("/projects").json()["projects"]
    assert row["id"] == listed["project"]


def test_the_project_list_names_the_default_and_whether_its_folder_exists(served, project):
    pid, path = project
    body = served.gateway.get("/projects").json()
    assert body["default"] == pid
    assert body["projects"][0]["exists"] is True
    assert body["projects"][0]["default_branch"] == "main"


BAD_REVS = ["-x", "a..b", "nobranch"]


@pytest.mark.parametrize("rev", BAD_REVS)
def test_a_bad_revision_is_400_on_every_route_that_takes_one(served, project, rev):
    pid, _ = project
    for target in (
        f"/git/log?project={pid}&branch={rev}",
        f"/scenes/a.py?project={pid}&rev={rev}",
        f"/history?project={pid}&branch={rev}",
    ):
        reply = served.gateway.get(target)
        assert reply.status == 400, target
        assert reply.json()["code"] == "bad_rev"


@pytest.mark.parametrize("commit", ["xyz1234", "abc", "a" * 41])
def test_a_history_commit_filter_must_be_hex_of_seven_to_forty_digits(served, project, commit):
    assert served.gateway.get(f"/history?commit={commit}").status == 400


def test_a_good_branch_name_and_a_good_commit_are_accepted(served, project):
    pid, path = project
    head = gitcmd.head(path)
    assert served.gateway.get(f"/git/log?project={pid}&branch=main").status == 200
    assert served.gateway.get(f"/scenes/a.py?project={pid}&rev={head}").status == 200
    assert served.gateway.get(f"/history?project={pid}&commit={head[:12]}").status == 200


def test_a_body_over_one_mebibyte_is_413(served):
    big = b"x" * (1024 * 1024 + 1)
    reply = served.gateway.call("PUT", "/prompts", raw_body=big)
    assert reply.status == 413 and reply.json()["code"] == "too_large"


def test_a_body_of_exactly_one_mebibyte_is_not_refused_for_its_size(served):
    reply = served.gateway.call("POST", "/git/commit", raw_body=b" " * (1024 * 1024))
    assert reply.status != 413


def test_a_range_of_the_first_ten_bytes_is_206_with_a_content_range(served):
    recording("abcdef012345", "a.mp4", bytes(range(100)))
    reply = served.gateway.get(
        "/media/recordings/abcdef012345/a.mp4", headers={"Range": "bytes=0-9"}
    )
    assert reply.status == 206
    assert reply.headers["Content-Range"] == "bytes 0-9/100"
    assert reply.data == bytes(range(10)) and reply.headers["Accept-Ranges"] == "bytes"


def test_open_ended_and_suffix_ranges_are_answered(served):
    recording("abcdef012345", "a.mp4", bytes(range(100)))
    target = "/media/recordings/abcdef012345/a.mp4"
    tail = served.gateway.get(target, headers={"Range": "bytes=5-"})
    assert tail.status == 206 and tail.data == bytes(range(5, 100))
    assert tail.headers["Content-Range"] == "bytes 5-99/100"
    last = served.gateway.get(target, headers={"Range": "bytes=-5"})
    assert last.status == 206 and last.data == bytes(range(95, 100))
    clipped = served.gateway.get(target, headers={"Range": "bytes=90-9999"})
    assert clipped.headers["Content-Range"] == "bytes 90-99/100"


def test_a_range_past_the_end_or_malformed_is_416(served):
    recording("abcdef012345", "a.mp4", bytes(range(100)))
    target = "/media/recordings/abcdef012345/a.mp4"
    for header in ("bytes=999999-", "bytes=50-10", "bytes=-0", "bytes=abc", "items=0-5", "bytes=-"):
        reply = served.gateway.get(target, headers={"Range": header})
        assert reply.status == 416, header
        assert reply.headers["Content-Range"] == "bytes */100"


def test_several_ranges_are_ignored_and_the_whole_file_is_sent(served):
    recording("abcdef012345", "a.mp4", bytes(range(100)))
    reply = served.gateway.get(
        "/media/recordings/abcdef012345/a.mp4", headers={"Range": "bytes=0-1,5-6"}
    )
    assert reply.status == 200 and reply.data == bytes(range(100))
    assert reply.headers["Accept-Ranges"] == "bytes"


def test_the_scenes_listing_shows_classes_sections_and_flags(served, project):
    pid, path = project
    body = served.gateway.get(f"/scenes?project={pid}").json()
    by_name = {s["name"]: s for s in body["scenes"]}
    assert set(by_name) == {"a.py", "hello.py"}
    row = by_name["a.py"]
    assert row["classes"] == ["A"] and row["sections"] == ["intro"]
    assert row["committed"] is True and row["approved"] is False and row["approval"] == "none"
    assert row["digest"] and row["bytes"] > 0 and row["mtime"] > 0 and row["captures"] == []
    assert "dirty" not in body and body["branch"] == "main"
    (path / "scenes" / "a.py").write_text(SRC + "\n")
    (path / "scenes" / "new.py").write_text("class B(Scene):\n    pass\n")
    body = served.gateway.get(f"/scenes?project={pid}").json()
    flags = {s["name"]: s["committed"] for s in body["scenes"]}
    assert flags["a.py"] is False and flags["new.py"] is False and flags["hello.py"] is True
    assert "dirty" not in body


def test_the_approval_state_follows_the_digest(served, project):
    pid, path = project
    first = {s["name"]: s for s in served.gateway.get(f"/scenes?project={pid}").json()["scenes"]}
    approvals.approve("a.py", first["a.py"]["digest"])
    now = {s["name"]: s for s in served.gateway.get(f"/scenes?project={pid}").json()["scenes"]}
    assert now["a.py"]["approval"] == "approved" and now["a.py"]["approved"] is True
    git(path, "commit", "-q", "--allow-empty", "-m", "noise")
    (path / "scenes" / "a.py").write_text(SRC + "# edit\n")
    after = {s["name"]: s for s in served.gateway.get(f"/scenes?project={pid}").json()["scenes"]}
    assert after["a.py"]["approval"] == "changed" and after["a.py"]["approved"] is False


def test_the_source_route_returns_the_script_its_digest_and_the_imports(served, project):
    pid, path = project
    (path / "scenes" / "helper.py").write_text("X = 1\n")
    (path / "scenes" / "b.py").write_text("import helper\nclass B(Scene):\n    pass\n")
    body = served.gateway.get(f"/scenes/b.py?project={pid}").json()
    assert body["source"].startswith("import helper")
    assert [f["path"] for f in body["files"]] == ["scenes/b.py", "scenes/helper.py"]
    assert len(body["digest"]) == 64 and body["rev"] == "working tree"


def test_the_source_route_reads_a_revision_from_git(served, project):
    pid, path = project
    first = gitcmd.head(path)
    (path / "scenes" / "a.py").write_text("class A(Scene):\n    pass\n# changed\n")
    old = served.gateway.get(f"/scenes/a.py?project={pid}&rev={first}").json()
    now = served.gateway.get(f"/scenes/a.py?project={pid}").json()
    assert old["source"] == SRC and "# changed" in now["source"]
    assert old["digest"] != now["digest"]


def test_the_source_route_honours_ref_and_leaves_the_working_tree_alone(served, project):
    pid, path = project
    first = gitcmd.head(path)
    (path / "scenes" / "a.py").write_text("class A(Scene):\n    pass\n# changed\n")
    for ref in (first, first[:12]):
        old = served.gateway.get(f"/scenes/a.py?project={pid}&ref={ref}").json()
        assert old["source"] == SRC and old["rev"] == ref
    assert "# changed" in (path / "scenes" / "a.py").read_text()
    assert gitcmd.branch(path) == "main"


@pytest.mark.parametrize("ref", BAD_REVS)
def test_the_source_route_refuses_a_bad_ref(served, project, ref):
    pid, _ = project
    reply = served.gateway.get(f"/scenes/a.py?project={pid}&ref={ref}")
    assert reply.status == 400
    assert reply.json()["code"] == "bad_rev"


def test_a_missing_scene_or_a_bad_scene_name_is_404(served, project):
    pid, _ = project
    assert served.gateway.get(f"/scenes/nope.py?project={pid}").status == 404
    assert served.gateway.get(f"/scenes/notes.txt?project={pid}").status == 404
    assert served.gateway.get(f"/scenes/os.py?project={pid}").status == 404


def test_the_git_log_joins_renders_to_their_commits(served, project):
    pid, path = project
    head = gitcmd.head(path)
    history.log({"project": pid, "commit": head, "branch": "main", "scene_file": "a.py",
                 "ok": True, "gif": f"{head[:12]}/a.gif", "source": "dashboard"})  # fmt: skip
    history.log({"project": pid, "commit": "f" * 40, "scene_file": "z.py", "ok": True})
    body = served.gateway.get(f"/git/log?project={pid}").json()
    newest = body["commits"][0]
    assert newest["commit"] == head and newest["branches"] == ["main"]
    assert newest["files"] >= 1 and newest["subject"].startswith("scene a:")
    assert [r["scene_file"] for r in newest["renders"]] == ["a.py"]
    assert body["commits"][-1]["renders"] == []
    assert body["default_branch"] == "main" and body["remote"] is False


def test_the_git_log_lists_every_branch_with_labels_and_honours_limit(served, project):
    pid, path = project
    git(path, "branch", "take/x")
    git(path, "switch", "-q", "take/x")
    (path / "scenes" / "t.py").write_text("class T(Scene):\n    pass\n")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "take work")
    git(path, "switch", "-q", "main")
    body = served.gateway.get(f"/git/log?project={pid}").json()
    labels = {c["subject"]: c["branches"] for c in body["commits"]}
    assert labels["take work"] == ["take/x"]
    assert len(served.gateway.get(f"/git/log?project={pid}&limit=1").json()["commits"]) == 1
    only = served.gateway.get(f"/git/log?project={pid}&branch=main").json()["commits"]
    assert "take work" not in [c["subject"] for c in only]
    assert served.gateway.get(f"/git/log?project={pid}&limit=0").status == 400


def test_the_branch_list_says_ahead_behind_worktree_and_take_flags(served, project):
    pid, path = project
    git(path, "branch", "take/x")
    git(path, "switch", "-q", "take/x")
    (path / "scenes" / "t.py").write_text("class T(Scene):\n    pass\n")
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "take work")
    git(path, "switch", "-q", "main")
    git(path, "branch", "crew/studio/repo")
    rows = {
        b["name"]: b for b in served.gateway.get(f"/git/branches?project={pid}").json()["branches"]
    }
    assert rows["take/x"]["ahead"] == 1 and rows["take/x"]["behind"] == 0
    assert rows["take/x"]["take"] is True and rows["take/x"]["bot"] is False
    assert rows["crew/studio/repo"]["bot"] is True
    assert rows["main"]["current"] is True and rows["main"]["default"] is True
    assert Path(rows["main"]["worktree"]).resolve() == path.resolve()
    assert rows["take/x"]["worktree"] is None


def test_the_git_status_names_a_busy_repository_and_no_dirty_paths(served, project):
    pid, path = project
    first = served.gateway.get(f"/git/status?project={pid}").json()
    assert "dirty" not in first and first["repo_busy"] is None
    (path / ".git" / "MERGE_HEAD").write_text(gitcmd.head(path) + "\n")
    body = served.gateway.get(f"/git/status?project={pid}").json()
    assert body["repo_busy"]["code"] == "repo_busy" and body["branch"] == "main"


def test_a_repository_that_is_gone_is_made_again_on_the_next_page_load(served, project):
    pid, path = project
    import shutil

    shutil.rmtree(path)
    assert served.gateway.get(f"/git/log?project={pid}").status == 200
    assert (path / "scenes" / "hello.py").is_file() and (path / ".git").exists()
    assert served.gateway.get("/projects").json()["projects"][0]["exists"] is True


def test_the_history_route_filters_and_caps_its_limit(served, project):
    pid, _ = project
    for number in range(5):
        history.log({"project": pid, "commit": f"{number}" * 40, "scene_file": f"s{number}.py",
                     "branch": "main", "ok": True})  # fmt: skip
    rows = served.gateway.get("/history?limit=2").json()["history"]
    assert [r["scene_file"] for r in rows] == ["s4.py", "s3.py"]
    one = served.gateway.get("/history?scene=s1.py").json()["history"]
    assert [r["scene_file"] for r in one] == ["s1.py"]
    assert served.gateway.get("/history?limit=abc").status == 400
    assert served.gateway.get("/history?scene=../x").status == 400


def test_the_recordings_listing_marks_a_clip_and_carries_the_sidecar(served):
    recording("abcdef012345", "intro-01.mp4")
    recording("abcdef012345", "intro.mp4")
    (paths.recordings_dir() / "abcdef012345" / "intro.mp4.json").write_text(
        '{"commit": "abcdef0123456789", "scene_file": "intro.py"}'
    )
    rows = served.gateway.get("/media/recordings").json()["files"]
    by_name = {r["name"]: r for r in rows}
    assert by_name["abcdef012345/intro-01.mp4"]["clip"] is True
    assert by_name["abcdef012345/intro.mp4"]["clip"] is False
    assert by_name["abcdef012345/intro.mp4"]["scene_file"] == "intro.py"
    assert set(by_name) == {"abcdef012345/intro-01.mp4", "abcdef012345/intro.mp4"}


def test_screenshots_list_and_serve(served):
    folder = paths.screenshots_dir()
    (folder / "shot-1.png").write_bytes(b"\x89PNG")
    assert [f["name"] for f in served.gateway.get("/media/screenshots").json()["files"]] == [
        "shot-1.png"
    ]
    assert served.gateway.get("/media/screenshots/shot-1.png").data == b"\x89PNG"
    assert served.gateway.get("/media/screenshots/other.png").status == 404


def test_the_queue_route_drops_the_requester(served):
    from art98_crew import queue

    queue.enqueue("render", 0, "someone@example.test", "a.py", config.load())
    body = served.gateway.get("/queue").json()
    assert body["entries"][0]["label"] == "a.py"
    assert "requester" not in body["entries"][0] and "someone" not in str(body)


def test_settings_never_contain_the_token_and_show_a_set_marker(served):
    config.update({"vm_token": TOKEN})
    reply = served.gateway.get("/settings")
    assert TOKEN not in reply.data.decode()
    body = reply.json()
    assert body["values"]["vm_token"] == {"set": True}
    assert any(f["key"] == "live_interval_ms" and f["lo"] == 250 for f in body["schema"])
    assert "desk" not in body["values"]


def test_the_token_is_masked_out_of_an_error_that_quotes_it(served):
    config.update({"vm_token": TOKEN})
    from art98_crew.errors import ToolError

    def leaky(request):
        raise ToolError(f"the VM said {TOKEN}", "guest_error")

    served.backend.router.add("GET", "/leaky", leaky)
    reply = served.gateway.get("/leaky")
    assert TOKEN not in reply.data.decode() and reply.status == 503


def test_the_prompts_route_returns_the_text(served):
    text = served.gateway.get("/prompts").json()["text"]
    assert text.strip() and "\n" in text


def test_the_status_route_has_the_desk_the_problems_the_render_and_the_owner_flag(served):
    body = served.gateway.get("/status").json()
    assert "desk" not in body and body["vm"] == "running" and body["token"] == "set"
    assert body["render"] == {"running": False} and body["owner"] is True
    assert body["media"] == {"recordings": 0, "screenshots": 0} and "problems" in body
    assert body["app"]["version"] and isinstance(body["ffmpeg"], bool)


def test_the_status_desk_part_is_cached_for_two_seconds(served, monkeypatch):
    desk = served.backend.tc.desk()
    calls = []
    real = desk.status
    monkeypatch.setattr(desk, "status", lambda: calls.append(1) or real())
    served.gateway.get("/status")
    served.gateway.get("/status")
    assert len(calls) == 1
    started, data = served.backend._status
    served.backend._status = (started - 3, data)
    served.gateway.get("/status")
    assert len(calls) == 2


def test_the_status_and_live_answers_are_not_cacheable(served):
    assert served.gateway.get("/status").headers["Cache-Control"] == "no-store"
    assert served.gateway.get("/render/current").headers["Cache-Control"] == "no-store"


def test_a_refused_request_is_logged_without_the_query_or_the_token(served):
    config.update({"vm_token": TOKEN})
    assert served.gateway.get(f"/history?limit={TOKEN}").status == 400
    time.sleep(0.1)
    lines = [line for line in served.log if "history" in line]
    assert len(lines) == 1 and "?" not in lines[0] and TOKEN not in lines[0]
    assert lines[0].startswith("GET /api/history 400")


def test_a_plain_200_answer_is_not_logged(served):
    assert served.gateway.get("/projects").status == 200
    assert served.gateway.get("/prompts").status == 200
    time.sleep(0.1)
    assert not [line for line in served.log if "projects" in line or "prompts" in line]


def test_a_polling_route_is_logged_once_in_fifty_answers(served):
    from art98_crew import http_server

    for _ in range(http_server.POLL_EVERY + 2):
        assert served.gateway.get("/render/current").status == 200
    time.sleep(0.1)
    lines = [line for line in served.log if "render/current" in line]
    assert len(lines) == 2 and all(line.startswith("GET /api/render/current 200") for line in lines)


def test_an_unknown_method_or_route_does_not_crash_the_server(served):
    assert served.gateway.call("DELETE", "/status").status == 404
    assert served.gateway.call("PATCH", "/settings", {}).status == 404
    assert served.gateway.get("/status").status == 200


def test_a_handler_that_raises_answers_500_without_the_stack(served):
    def broken(request):
        raise RuntimeError("secret detail")

    served.backend.router.add("GET", "/broken", broken)
    reply = served.gateway.get("/broken")
    assert reply.status == 500 and reply.json()["code"] == "internal"
    assert "secret detail" not in reply.data.decode()


def test_the_traceback_of_a_broken_handler_is_logged_without_the_token(served, capfd):
    config.update({"vm_token": TOKEN})

    def broken(request):
        raise RuntimeError(f"failed with {TOKEN}")

    served.backend.router.add("GET", "/broken", broken)
    assert served.gateway.get("/broken").status == 500
    seen = capfd.readouterr().err
    assert "RuntimeError" in seen and TOKEN not in seen


def test_a_path_without_the_api_prefix_answers_no_route_naming_method_and_path(served):
    reply = served.gateway.get("/status", bare=True)
    assert reply.status == 404
    body = reply.json()
    assert body["code"] == "no_route"
    assert "GET /status" in body["error"]
    assert "fault in the app" in body["error"]


def test_the_health_probe_answers_without_the_prefix_and_without_a_signature(served):
    reply = served.gateway.get("/health", signed=False, principal=None)
    assert reply.status == 200 and reply.json()["status"] == "ok"


def test_every_route_in_the_table_sits_under_the_api_prefix(served):
    assert served.backend.router.routes
    for _method, pattern, _function in served.backend.router.routes:
        assert pattern.pattern.startswith("/api/")


def test_an_unknown_route_under_the_prefix_names_the_path_and_not_the_signature(served):
    reply = served.gateway.get("/nothing-here")
    assert reply.status == 404 and reply.json()["code"] == "no_route"
    assert "GET /api/nothing-here" in reply.json()["error"]
