"""The README and the docs pages name every setting, error code and tool."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from art98_crew import config, tools

ROOT = Path(__file__).resolve().parents[2]


# The README is short and links to the pages in docs/. Together they must say everything, so the
# checks below read the README followed by every docs page.
PAGES = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
README = "\n".join(page.read_text(encoding="utf-8") for page in PAGES)


MANUAL = (ROOT / "docs" / "manual-check.md").read_text(encoding="utf-8")


SHIPPED_SPRINTS = [1, 2, 3, 4]  # each sprint's close task adds its number here


def error_codes() -> set[str]:
    """Every error code the package can return: ToolError calls and the few code tables."""
    found: set[str] = set()
    for path in (ROOT / "art98_crew").glob("*.py"):
        source = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if getattr(func, "id", getattr(func, "attr", None)) != "ToolError":
                continue
            if len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                found.add(str(node.args[1].value))
            for keyword in node.keywords:
                if keyword.arg == "code" and isinstance(keyword.value, ast.Constant):
                    found.add(str(keyword.value.value))
        found.update(re.findall(r'return\s*\(\s*"([a-z_]+)"', source))
        found.update(re.findall(r'\bcode = "([a-z_]+)"', source))
        found.update(re.findall(r'failure = \(\s*"([a-z_]+)"', source))
        found.update(re.findall(r'"code": "([a-z_]+)"', source))
    return found


def test_the_readme_has_both_install_routes_and_the_two_setup_settings():
    assert "kirocrew app install https://github.com/StanLukuvka/98artware-kirocrew.git" in README
    assert (
        "git -C /path/to/98artware-kirocrew archive HEAD --prefix=art98/ | tar -x -C /tmp" in README
    )
    assert "kirocrew app install /tmp/art98" in README
    assert "art98_dir" in README and "vm_token" in README
    assert "including .lad/" in " ".join(README.split())


def test_the_readme_names_every_setting():
    missing = [f.key for f in config.FIELDS if f"`{f.key}`" not in README]
    assert missing == []


def test_the_readme_explains_every_error_code_in_a_line_of_the_troubleshooting_table():
    codes = error_codes()
    assert len(codes) > 40
    rows = {m.group(1) for m in re.finditer(r"^\| `([a-z0-9_]+)` \|", README, re.M)}
    assert sorted(codes - rows) == []


def test_the_readme_lists_all_twenty_one_desk_tools_and_the_request_desks_three():
    names = {m.group(1) for m in re.finditer(r"^\| `(art98_[a-z0-9_]+)` \|", README, re.M)}
    assert set(tools.TOOLS) <= names and len(tools.profile_tools("desk")) == 21


def test_the_readme_explains_the_approval_click_and_that_an_unattended_job_needs_off():
    flat = " ".join(README.split())
    assert "The approval click is the Render button on the Artware98 page" in flat
    assert "an agent's render of the same content works" in flat
    assert "`not_approved` again" in flat
    assert "`render_approval` set to `off`" in flat and "unattended" in flat


def test_the_readme_says_what_it_will_not_do_and_warns_about_the_shell_history():
    assert "## What it will not do" in README
    assert "shell history" in README
    assert "never resets, rebases, force-pushes or rewrites history" in " ".join(README.split())


def test_every_bot_file_and_click_label_present_is_named_in_the_readme():
    flat = " ".join(README.split())
    for bot in sorted((ROOT / "bots").glob("*.kirobot")) if (ROOT / "bots").is_dir() else []:
        assert bot.name in README
    guide = (ROOT / "docs" / "studio-bot.md").read_text(encoding="utf-8")
    clicks = guide.split("## The eight clicks", 1)[1].split("\n## ", 1)[0]
    labels = {" ".join(m.group(1).split()) for m in re.finditer(r"\*\*([^*]+)\*\*", clicks)}
    assert {"Import from file", "Add abilities", "Workers at once", "Weekly report"} <= labels
    assert len(re.findall(r"^\d\. ", clicks, re.M)) == 8
    for label in labels:
        assert label in flat, label
    assert "docs/studio-bot.md" in README


def test_the_readme_lists_the_studio_bot_the_takes_tab_and_the_compare_view():
    flat = " ".join(README.split())
    for phrase in (
        "# The Studio bot",
        "## Takes",
        "**Use this take**",
        "**Approve**",
        "**Compare**",
        "art98_new_take",
        "**Discard take**",
        "Recordings tab",
        "Propose milestones for your goal",
        "Workers at once",
        "Trust mode",
        "21 tools",
    ):
        assert phrase in flat, phrase


def test_the_manual_check_has_a_section_for_each_shipped_sprint():
    for number in SHIPPED_SPRINTS:
        assert f"## Sprint {number} quick check" in MANUAL
        assert f"## Sprint {number} manual VM check" in MANUAL
    assert "| # | Step | Expect | Result |" in MANUAL
    for number in SHIPPED_SPRINTS:
        assert re.search(rf"^\| V{number}-1 \|.*\| \|$", MANUAL, re.M), number


def test_the_security_notes_exist_and_name_the_token_the_render_and_the_git_rules():
    text = (ROOT / "docs" / "security.md").read_text(encoding="utf-8")
    for phrase in ("token_file", "not a sandbox", "approval", "allowlist", "scrubbed environment"):
        assert phrase in text


def test_the_readme_describes_the_page_its_tabs_the_side_panel_and_the_owner_only_actions():
    flat = " ".join(README.split())
    for phrase in (
        "## The Artware98 page",
        "Scenes",
        "Recordings",
        "History",
        "Settings",
        "side-panel tab",
        "Sync with a git remote",
        "?token=",
        "write-only",
        "remote_url",
        "never forced",
    ):
        assert phrase in flat, phrase


def test_the_setup_skill_says_the_owner_presses_push_on_the_page():
    text = (ROOT / "skills" / "art98-setup" / "SKILL.md").read_text(encoding="utf-8")
    assert "the owner presses Push on the Artware98 page" in text
    assert "you never push" in text


def test_the_request_desk_guide_has_the_seven_clicks_and_the_readme_repeats_them():
    flat = " ".join(README.split())
    guide = (ROOT / "docs" / "request-desk.md").read_text(encoding="utf-8")
    clicks = guide.split("## The seven clicks", 1)[1].split("\n## ", 1)[0]
    labels = {" ".join(m.group(1).split()) for m in re.finditer(r"\*\*([^*]+)\*\*", clicks)}
    assert {"Import from file", "Add abilities", "Workers at once", "Share Slack access"} <= labels
    assert len(re.findall(r"^\d\. ", clicks, re.M)) == 7
    for label in labels:
        assert label in flat, label
    assert "docs/request-desk.md" in README and "art98-desk.kirobot" in README
    assert "!channel bot art98-desk" in flat and "!channel bot art98-desk" in guide


def test_the_readme_has_the_request_desk_reach_table_the_warning_and_every_limit_code():
    flat = " ".join(README.split())
    section = (ROOT / "docs" / "request-desk.md").read_text(encoding="utf-8")
    for surface in ("Slack channel", "Slack thread", "Discord", "Telegram", "Shared crew"):
        assert surface in section, surface
    assert "Share Slack access lets people use the bot as you" in flat
    for code in ("queue_full", "requester_busy", "rate_limited", "bad_fields", "too_large"):
        assert f"`{code}`" in section, code
    for key in ("allow_requests", "request_queue_max", "request_per_hour", "request_timeout_s"):
        assert f"`{key}`" in section, key
    for tool in ("art98_request_templates", "art98_request_scene", "art98_request_status"):
        assert f"`{tool}`" in README
    assert "Normal mode" in flat and "Workers at once" in flat


def test_the_security_notes_say_what_the_request_templates_protect_and_what_they_do_not():
    text = " ".join((ROOT / "docs" / "security.md").read_text(encoding="utf-8").split())
    for phrase in (
        "## The Request desk",
        "What they protect",
        "What they do not protect",
        "Crew's default worker tools",
        "Share Slack access",
        "Normal mode",
        "byte-identical",
    ):
        assert phrase in text, phrase
