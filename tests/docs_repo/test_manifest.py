"""The manifest, the agent files and the skill folders: shape, paths and Crew's own validators."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


CREW_PYTHON = Path.home() / ".kiro/crew-venv/bin/python"


EXCLUDED_KEYS = {"agentTools", "credentialMasks", "agentReadOnlyDirs"}


@pytest.fixture(scope="module")
def manifest() -> dict:
    return json.loads((ROOT / "app.json").read_text(encoding="utf-8"))


def _agents(manifest: dict) -> dict[str, dict]:
    return {
        Path(p).name: json.loads((ROOT / p).read_text(encoding="utf-8"))
        for p in manifest.get("agents", [])
    }


def test_the_manifest_names_the_app_and_its_platform(manifest):
    assert manifest["name"] == "art98"
    assert manifest["minKiroCrewVersion"] == "0.14.0"
    assert manifest["platform"] == {"os": ["linux"]}
    assert manifest["license"] == "MIT"


def test_every_path_the_manifest_names_exists(manifest):
    names = [manifest["iconPath"], *manifest["agents"], *manifest["skills"]]
    for server in manifest.get("mcpServers", {}).values():
        args = server.get("args", [])
        if args and args[0].endswith(".py"):
            names.append(args[0])
    for name in names:
        assert (ROOT / name).exists(), name


def test_the_icon_is_a_256_pixel_png(manifest):
    data = (ROOT / manifest["iconPath"]).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert int.from_bytes(data[16:20], "big") == 256
    assert int.from_bytes(data[20:24], "big") == 256


def test_every_agent_resource_names_a_skill_the_app_ships(manifest):
    shipped = {Path(p).name for p in manifest["skills"]}
    for name, spec in _agents(manifest).items():
        for entry in spec.get("resources", []):
            assert entry.startswith("skill://"), (name, entry)
            assert entry.split("/skills/art98/", 1)[1].split("/", 1)[0] in shipped, (name, entry)


def test_the_limits_on_tabs_and_controls_hold(manifest):
    contributes = manifest.get("contributes", {})
    assert len(contributes.get("panelTabs", [])) <= 8
    assert len(contributes.get("sessionControls", [])) <= 2
    assert len(contributes.get("commands", [])) <= 20


def test_a_command_names_an_agent_the_app_ships(manifest):
    names = {spec["name"] for spec in _agents(manifest).values()}
    for command in manifest.get("contributes", {}).get("commands", []):
        assert command["agent"] in names


def test_git_is_an_optional_command(manifest):
    assert "git" in manifest["dependencies"]["optionalCommands"]


def test_the_manifest_names_no_feature_the_requirements_exclude(manifest):
    text = json.dumps(manifest)
    for key in EXCLUDED_KEYS | {"proposeCrewmate", "botChatServers"}:
        assert key not in text
    assert "bots" not in manifest.get("permissions", {})


def test_no_agent_has_a_shell_file_or_web_tool(manifest):
    banned = ("execute_bash", "fs_read", "fs_write", "web_")
    for name, spec in _agents(manifest).items():
        for tool in spec["tools"] + spec.get("allowedTools", []):
            assert not tool.startswith(banned), (name, tool)
        assert spec["includeMcpJson"] is False


def test_crews_own_validators_accept_the_manifest_and_agents():
    if not CREW_PYTHON.exists():
        pytest.skip("Crew's Python is not installed here")
    done = subprocess.run(
        [str(CREW_PYTHON), "-B", str(ROOT / "tools/check_manifest.py")],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.stdout.strip().splitlines()[-1] == "ok", done.stdout + done.stderr


def test_the_backend_is_a_signed_python_server_on_an_automatic_port(manifest):
    backend = manifest["backend"]
    assert backend == {
        "entryPoint": "backend/server.py",
        "type": "python",
        "port": "auto",
        "healthCheck": "/health",
        "signedPrincipal": True,
    }
    assert (ROOT / backend["entryPoint"]).is_file()


def test_the_permissions_name_the_api_prefix_and_ask_for_no_network(manifest):
    permissions = manifest["permissions"]
    assert permissions["api"] == ["/apps/art98/api"]
    assert permissions["storage"] is True and permissions["network"] is False
    assert "cron" not in permissions  # the cron arrives with Sprint 5


def test_the_page_is_declared_with_its_route_label_and_icon(manifest):
    assert manifest["ui"] == {
        "entry": "index.mjs",
        "pages": [{"route": "/apps/art98", "label": "Artware98", "icon": "Monitor"}],
    }
    assert (ROOT / "ui" / manifest["ui"]["entry"]).is_file()


def test_the_side_panel_tab_is_valid_and_its_module_exists(manifest):
    tabs = manifest["contributes"]["panelTabs"]
    assert len(tabs) == 1 and len(tabs) <= 8
    tab = tabs[0]
    assert tab["id"] == "desktop" and tab["title"] == "Artware98" and tab["icon"] == "Monitor"
    for key in ("id", "title", "menuLabel", "entry"):
        assert isinstance(tab[key], str) and 0 < len(tab[key]) <= 100, key
    assert (ROOT / "ui" / tab["entry"]).is_file()
    assert "sessionControls" not in manifest["contributes"]  # the chip arrives in Sprint 5


def test_the_manifest_has_the_desk_server_and_the_requests_server_with_its_profile(manifest):
    servers = manifest["mcpServers"]
    assert set(servers) == {"desk", "requests"}
    assert servers["desk"]["args"] == ["mcp_server/server.py"]
    assert servers["requests"]["command"] == "python3"
    assert servers["requests"]["args"] == ["mcp_server/server.py", "--profile", "requests"]
    assert set(servers["requests"]["autoApprove"]) == {
        "art98_request_templates",
        "art98_request_scene",
        "art98_request_status",
        "art98_help",
    }
