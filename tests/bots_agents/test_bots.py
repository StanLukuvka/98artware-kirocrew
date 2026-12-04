"""The bot-file builder: the same bytes every time, every cap, and Crew's own reader."""

from __future__ import annotations

import importlib.util
import io
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from art98_crew import approvals, gitcmd, history, tools
from tests.gateway import SCENE
from tests.git_env import git, requires_git
from tools import build_bots

ROOT = Path(__file__).resolve().parents[2]


TINY = Path(__file__).resolve().parents[1] / "fixtures" / "bots" / "tiny"


CREW_PYTHON = Path.home() / ".kiro/crew-venv/bin/python"


ALLOWED = {"kirobot.json", "agent.json", "rules.json", "goals.json", "crons.json"}


@pytest.fixture
def bot(tmp_path):
    """A copy of the tiny bot folder to break."""
    target = tmp_path / "tiny"
    shutil.copytree(TINY, target)
    return target


def edit(folder: Path, name: str, change) -> None:
    path = folder / name
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(change(data) or data, indent=2) + "\n", encoding="utf-8")


def build(folder: Path) -> bytes:
    return build_bots.build_bundle(folder, ROOT)


def refused(folder: Path, fragment: str) -> None:
    with pytest.raises(build_bots.BotError) as error:
        build(folder)
    assert fragment in str(error.value), str(error.value)


def card(folder: Path) -> subprocess.CompletedProcess:
    """Run the builder's card check with Crew's own reader (skips when Crew is not here)."""
    if importlib.util.find_spec("kiro_crew") is None and not CREW_PYTHON.exists():
        pytest.skip("Crew's Python is not installed here")
    python = CREW_PYTHON if CREW_PYTHON.exists() else "python3"
    return subprocess.run(
        [str(python), "-B", str(ROOT / "tools/build_bots.py"), str(folder), "--card"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_the_tiny_bot_builds_twice_to_the_same_bytes(bot, tmp_path):
    first = build(bot)
    again = build(bot)
    copy = tmp_path / "copy" / "tiny"
    shutil.copytree(bot, copy)
    assert first == again == build(copy)


def test_a_link_file_copies_the_apps_own_skill_so_the_two_never_drift(bot, tmp_path):
    app = tmp_path / "app"
    (app / "skills" / "tiny-skill").mkdir(parents=True)
    (app / "skills" / "tiny-skill" / "SKILL.md").write_text("the app's text\n", encoding="utf-8")
    skill = bot / "skills" / "tiny-skill"
    (skill / "SKILL.md").unlink()
    (skill / "SKILL.md.link").write_text("see skills/tiny-skill\n", encoding="utf-8")
    import io

    with zipfile.ZipFile(io.BytesIO(build_bots.build_bundle(bot, app))) as archive:
        assert archive.read("skills/tiny-skill/SKILL.md") == b"the app's text\n"
        assert not [n for n in archive.namelist() if n.endswith(".link")]
    (app / "skills" / "tiny-skill" / "SKILL.md").unlink()
    with pytest.raises(build_bots.BotError, match="has no skills/tiny-skill/SKILL.md"):
        build_bots.build_bundle(bot, app)


def test_check_says_whether_the_committed_file_matches(bot, capsys):
    assert build_bots.main(["x", str(bot)]) == 0
    assert build_bots.same_bundle((bot.parent / "tiny.kirobot").read_bytes(), build(bot))
    assert build_bots.main(["x", str(bot), "--check"]) == 0
    assert "matches" in capsys.readouterr().out
    edit(bot, "goals.json", lambda d: d.update(longTerm="Another goal."))
    assert build_bots.main(["x", str(bot), "--check"]) == 1
    assert "does not match" in capsys.readouterr().out
    assert build_bots.main(["x"]) == 2


def test_a_json_part_over_64_kb_is_refused(bot):
    edit(bot, "rules.json", lambda d: d.update(extra="x" * 65 * 1024))
    refused(bot, "rules.json is over 64 KB")


def test_a_thirty_third_skill_is_refused(bot):
    edit(
        bot,
        "kirobot.json",
        lambda d: d.update(skills=[{"name": f"s{i}", "source": "bundled"} for i in range(33)]),
    )
    refused(bot, "at most 32 skills")


def test_a_seventeenth_cron_is_refused(bot):
    jobs = [{"name": f"j{i}", "cron_expr": "0 9 * * 1", "message": "go"} for i in range(17)]
    (bot / "crons.json").write_text(json.dumps(jobs), encoding="utf-8")
    refused(bot, "at most 16 crons")


def test_rules_of_4001_characters_are_refused_and_4000_pass(bot):
    edit(bot, "rules.json", lambda d: d.update(rules="r" * 4001))
    refused(bot, "over 4000 characters")
    edit(bot, "rules.json", lambda d: d.update(rules="r" * 4000))
    assert build(bot)


def test_a_25_character_name_is_refused_and_24_pass(bot):
    edit(bot, "kirobot.json", lambda d: d.update(name="n" * 25))
    refused(bot, "name is 1 to 24 characters")
    edit(bot, "kirobot.json", lambda d: d.update(name="n" * 24))
    assert build(bot)


def test_an_mcp_server_or_a_skill_list_in_agent_json_is_refused(bot):
    (bot / "agent.json").write_text(json.dumps({"mcpServers": {"x": {}}}), encoding="utf-8")
    refused(bot, "agent.json holds mcpServers")
    (bot / "agent.json").write_text(json.dumps({"skills": ["x"]}), encoding="utf-8")
    refused(bot, "agent.json holds skills")


def test_a_script_cron_is_refused(bot):
    jobs = [{"name": "j", "cron_expr": "0 9 * * 1", "script": "x.py:run"}]
    (bot / "crons.json").write_text(json.dumps(jobs), encoding="utf-8")
    refused(bot, "script")


@pytest.mark.parametrize("key", ["allowedTools", "autoApprove", "permissions"])
def test_a_grant_key_in_agent_json_is_refused(bot, key):
    (bot / "agent.json").write_text(json.dumps({key: ["x"]}), encoding="utf-8")
    refused(bot, f"agent.json holds {key}")


def test_a_skill_file_over_256_kb_and_a_missing_skill_folder_are_refused(bot):
    (bot / "skills" / "tiny-skill" / "SKILL.md").write_text("x" * (257 * 1024), encoding="utf-8")
    refused(bot, "is over 256 KB")
    shutil.rmtree(bot / "skills")
    refused(bot, "each bundled skill needs its folder")


def test_more_than_64_entries_and_stray_files_are_refused(bot):
    for i in range(70):
        (bot / "skills" / "tiny-skill" / f"f{i}.md").write_text("x", encoding="utf-8")
    refused(bot, "at most 64 entries")
    shutil.rmtree(bot / "skills" / "tiny-skill")
    (bot / "skills" / "tiny-skill").mkdir()
    (bot / "skills" / "tiny-skill" / "SKILL.md").write_text("x", encoding="utf-8")
    (bot / "notes.txt").write_text("x", encoding="utf-8")
    refused(bot, "notes.txt")


def test_the_wrong_format_and_a_missing_agent_file_are_refused(bot):
    edit(bot, "kirobot.json", lambda d: d.update(format="other"))
    refused(bot, "format is")
    edit(bot, "kirobot.json", lambda d: d.update(format="kirocrew.kirobot"))
    (bot / "agent.json").unlink()
    refused(bot, "no agent.json")


def test_crews_reader_accepts_the_tiny_bot_and_shows_its_card(bot):
    done = card(bot)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "title: Import Bot" in done.stdout and "tiny" in done.stdout
    assert "goal: Say hello once a week." in done.stdout
    assert "crons: 1 Weekly hello (0 9 * * 1)" in done.stdout
    assert "skills it brings: tiny-skill" in done.stdout
    assert "approval: normal" in done.stdout
    assert "not bring over" not in done.stdout


def test_adding_key_results_makes_a_not_imported_entry_appear(bot):
    edit(bot, "goals.json", lambda d: d.update(keyResults=[{"title": "x"}]))
    done = card(bot)
    assert done.returncode == 1
    assert "keyResults" in done.stdout


def test_crews_reader_refuses_a_credential_looking_text(bot):
    edit(bot, "rules.json", lambda d: d.update(rules="token=abcdefghijklmnop1234567890"))
    done = card(bot)
    assert done.returncode == 1 and "credential" in done.stdout
    assert not (bot.parent / "tiny.kirobot").exists()


STUDIO = ROOT / "bots" / "art98-studio"


STUDIO_FILE = ROOT / "bots" / "art98-studio.kirobot"


def studio_zip() -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(STUDIO_FILE.read_bytes()))


def studio_part(name: str):
    with studio_zip() as archive:
        return json.loads(archive.read(name))


def test_the_committed_studio_file_is_what_the_builder_makes():
    assert build_bots.same_bundle(STUDIO_FILE.read_bytes(), build_bots.build_bundle(STUDIO, ROOT))
    assert build_bots.main(["x", str(STUDIO), "--check"]) == 0


def test_the_studio_file_holds_only_the_allowed_entries():
    with studio_zip() as archive:
        names = archive.namelist()
    assert names == sorted(names)
    assert set(names) == ALLOWED | {"skills/art98-studio/SKILL.md"}


def test_the_studio_manifest_names_the_bot_the_skill_and_the_sender():
    manifest = studio_part("kirobot.json")
    assert manifest["name"] == "art98-studio" and len(manifest["name"]) <= 24
    assert manifest["skills"] == [{"name": "art98-studio", "source": "bundled"}]
    assert manifest["sender"] == {"label": "98artware-kirocrew"}
    assert manifest["description"].count(".") <= 2 and "\n" not in manifest["description"]
    assert studio_part("agent.json") == {}
    assert set(studio_part("goals.json")) == {"longTerm"}


def test_the_studio_card_has_the_goal_two_crons_one_skill_and_nothing_left_out():
    done = card(STUDIO)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "goal: Publish one 20 to 40 second Windows 98 short a week." in done.stdout
    assert "crons: 2 Studio weekly brief (0 9 * * 1), Studio check-in (0 16 * * 5)" in done.stdout
    assert "skills it brings: art98-studio" in done.stdout
    assert "approval: normal" in done.stdout and "risk: normal" in done.stdout
    assert "not bring over" not in done.stdout


def test_the_rules_hold_every_point_in_order_and_push_only_as_a_thing_never_to_do():
    rules = studio_part("rules.json")["rules"]
    assert len(rules) <= 4000
    for needle in ("Scenes folder:", "Take:", "session_create", "session_send", "never"):
        assert needle in rules or needle.capitalize() in rules, needle
    order = [
        "Scope.", "Role.", "Briefs.", "Takes.", "Fixes.", "Check-in.", "Merging.", "Never.", "Stop."
    ]  # fmt: skip
    positions = [rules.index(word) for word in order]
    assert positions == sorted(positions)
    for sentence in re.split(r"(?<=[.])\s+", rules):
        if re.search(r"\bpush\b", sentence):
            assert re.search(r"\b[Nn]ever\b[^.]*\bpush\b", sentence), sentence
    for word in ("disabled", "not_approved", "no_token", "Use this take", "Discard take"):
        assert word in rules
    assert "token" in rules and not re.search(r"/home/|/Users/|[A-Z]:\\", rules)
    assert not re.search(r"\b[0-9a-f]{32,}\b", rules)


@requires_git
def test_a_week_with_the_fake_desk_take_save_render_takes_use_and_discard(
    served, project, new_worktree, render_context
):
    pid, main = project
    served.gateway.put("/settings", {"render_approval": "owner"})
    worktree = new_worktree(main, "bot-worktree", "crew/art98-studio/art98")
    worker = render_context(worktree)

    def call(name, args=None):
        return tools.call(name, args or {}, worker)[0]

    status = call("art98_status")
    assert status["repo"]["worktree"] == "linked" and status["repo"]["project"] == pid
    take = call("art98_new_take", {"take": "w49-a"})
    branch = take["branch"]
    assert branch == "crew/art98-studio/take-w49-a" and take["worktree"] == "linked"
    keep = {"take": "w49-a", "branch": branch}
    first = call(
        "art98_save_scene",
        {"name": "w49_a.py", "source": SCENE, "message": "first draft", **keep},
    )
    second = call(
        "art98_save_scene",
        {"name": "w49_a.py", "source": SCENE + "# longer ending\n", **keep},
    )
    assert first["ok"] and second["ok"] and second["commit"] != first["commit"]
    wrong = {"name": "w49_a.py", "source": SCENE, "take": "w49-a", "branch": "main"}
    assert call("art98_save_scene", wrong)["code"] == "wrong_branch"
    assert git(worktree, "branch", "--show-current").strip() == "crew/art98-studio/art98"

    blocked = call("art98_render", {"animation": "w49_a.py", **keep})
    assert blocked["code"] == "not_approved" and len(blocked["digest"]) == 64
    approve = served.gateway.post(
        "/approve", {"project": pid, "animation": "w49_a.py", "rev": branch}
    )
    assert approve.status == 200 and approve.json()["digest"] == blocked["digest"]
    rendered = call("art98_render", {"animation": "w49_a.py", **keep, "wait_s": 30})
    assert rendered["ok"] is True and rendered["commit"] == second["commit"]
    assert rendered["gif"].startswith(second["commit"][:12])

    listed = call("art98_takes", {"copy_to_cwd": True})
    (row,) = [t for t in listed["takes"] if t["branch"] == branch]
    assert row["head"] == second["commit"] and row["ahead"] == 2 and row["behind"] == 0
    assert [f["path"] for f in row["files"]] == ["scenes/w49_a.py"]
    assert (
        "+# longer ending"
        in call("art98_diff", {"a": "main", "b": branch, "from_fork": True})["diff"]
    )
    assert row["diff_excerpt"].startswith("diff --git")
    assert row["recordings"][0]["gif_ref"] == rendered["gif"]
    assert (worktree / listed["gifs_in_cwd"][0]).read_bytes()[:3] == b"GIF"
    assert history.by_commit(pid, [second["commit"]])[second["commit"]][0]["ok"] is True

    other = call("art98_new_take", {"take": "w49-b"})
    assert other["ok"] and other["branch"] == "crew/art98-studio/take-w49-b"
    before = gitcmd.head(main)
    used = served.gateway.post("/git/use-take", {"project": pid, "take": branch})
    assert used.status == 200 and used.json()["head"] == second["commit"]
    assert git(main, "rev-parse", "main").strip() == second["commit"] != before
    assert git(main, "rev-parse", branch).strip() == second["commit"]
    assert git(main, "branch", "--show-current").strip() == "main"
    assert approvals.is_approved("w49_a.py", rendered_digest(second["commit"], main))
    dropped = served.gateway.post("/git/discard-take", {"project": pid, "take": other["branch"]})
    assert dropped.status == 200 and other["branch"] not in git(main, "branch")


def rendered_digest(commit: str, main) -> str:
    from art98_crew import scenes

    files = scenes.collect(scenes.revision_reader(main, commit), "w49_a.py")
    return scenes.digest(files)


DESK = ROOT / "bots" / "art98-desk"


DESK_FILE = ROOT / "bots" / "art98-desk.kirobot"


TEMPLATE_IDS = ("notepad-says", "message-box", "calculator", "paint-doodle")


def desk_part(name: str):
    with zipfile.ZipFile(io.BytesIO(DESK_FILE.read_bytes())) as archive:
        return json.loads(archive.read(name))


def test_the_committed_desk_file_is_what_the_builder_makes():
    assert build_bots.same_bundle(DESK_FILE.read_bytes(), build_bots.build_bundle(DESK, ROOT))
    assert build_bots.main(["x", str(DESK), "--check"]) == 0


def test_the_desk_file_carries_no_skill_no_cron_and_no_grant():
    with zipfile.ZipFile(io.BytesIO(DESK_FILE.read_bytes())) as archive:
        names = archive.namelist()
    assert names == sorted(names) and set(names) == ALLOWED
    assert desk_part("crons.json") == [] and desk_part("agent.json") == {}
    manifest = desk_part("kirobot.json")
    assert manifest["name"] == "art98-desk" and manifest["skills"] == []
    assert manifest["sender"] == {"label": "98artware-kirocrew"}
    assert set(desk_part("goals.json")) == {"longTerm"}


def test_crews_reader_accepts_the_desk_bundle_and_its_card_says_normal_no_cron_no_skill():
    done = card(DESK)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "goal: Answer Windows 98 GIF requests from the team with fixed templates" in done.stdout
    assert "crons: 0" in done.stdout and "skills it brings: (none)" in done.stdout
    assert "approval: normal" in done.stdout and "not bring over" not in done.stdout


def test_the_desk_rules_name_the_four_templates_and_forbid_shell_and_python():
    rules = desk_part("rules.json")["rules"]
    assert len(rules) <= 4000
    for template in TEMPLATE_IDS:
        assert template in rules
    assert re.search(r"Never write, edit or run Python or shell commands", rules)
    assert re.search(r"Never use a shell tool or a file tool", rules)
    assert "Never use file_send" in rules and "art98_request_scene" in rules
    for code in ("busy", "queue_full", "requester_busy", "rate_limited", "bad_fields", "too_large"):
        assert code in rules
    assert not re.search(r"/home/|/Users/|[A-Z]:\\|~/", rules)
    assert not re.search(r"\b[0-9a-f]{32,}\b", rules)
    order = ["Scope.", "Workers.", "Fields.", "Reply.", "Refuse.", "Never.", "Stop."]
    positions = [rules.index(word) for word in order]
    assert positions == sorted(positions)
