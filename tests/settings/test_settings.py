"""Settings in one place: schema, secrets, checks, restart, configSchema, Request desk."""

from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path

import pytest

from art98_crew import config, paths, settings_check
from art98_crew.errors import ToolError

ROOT = Path(__file__).resolve().parents[2]


TOKEN = "vm-token-1234567890-abcdef"


CF_ID = "cf-client-id-1234.access"


CF_SECRET = "cf-secret-value-ABCDEF-9876"


HEADER_TEXT = f"CF-Access-Client-Id: {CF_ID}\nCF-Access-Client-Secret: {CF_SECRET}"


def files(data: Path) -> dict[str, str]:
    return {p.name: p.read_text() for p in data.iterdir() if p.is_file() and p.suffix == ".json"}


def test_every_setting_has_a_group_a_doc_and_a_known_apply_mode():
    groups = {key for key, _ in config.GROUPS}
    for field in config.FIELDS:
        assert field.group in groups and field.doc, field.key
        assert field.apply in ("now", "page", "restart"), field.key
    assert [f.key for f in config.FIELDS if f.apply == "restart"] == ["art98_dir"]


def test_the_secret_settings_are_the_token_and_the_render_server_headers():
    assert sorted(f.key for f in config.FIELDS if f.secret) == [
        "render_server_headers",
        "vm_token",
    ]


def test_the_manifest_config_schema_is_generated_from_the_one_table():
    manifest = json.loads((ROOT / "app.json").read_text())
    assert manifest["setup"]["configSchema"] == config.json_schema()


def test_the_json_schema_has_no_default_for_a_secret_and_marks_it_write_only():
    props = config.json_schema()["properties"]
    for key in ("vm_token", "render_server_headers"):
        assert props[key]["writeOnly"] is True and "default" not in props[key]
    assert props["render_target"]["enum"] == ["local", "server"]
    assert props["render_timeout_s"]["minimum"] == 60 and props["allow_render"]["default"] is False


def test_local_is_the_default_render_target():
    cfg = config.load()
    assert cfg.render_target == "local" and cfg.render_server_url == ""
    assert cfg.render_server_headers == ()


def test_a_secret_goes_to_secrets_json_and_never_to_config_json(data):
    config.update({"vm_token": TOKEN, "render_server_headers": HEADER_TEXT, "gif_quality": "large"})
    saved = files(data)
    assert TOKEN in saved["secrets.json"] and CF_SECRET in saved["secrets.json"]
    assert TOKEN not in saved["config.json"] and CF_SECRET not in saved["config.json"]
    assert json.loads(saved["config.json"]) == {"gif_quality": "large"}
    mode = stat.S_IMODE(os.stat(data / "secrets.json").st_mode)
    assert mode == 0o600
    cfg = config.load()
    assert cfg.vm_token == TOKEN
    assert dict(cfg.render_server_headers) == {
        "CF-Access-Client-Id": CF_ID,
        "CF-Access-Client-Secret": CF_SECRET,
    }


def test_the_public_view_and_the_problems_never_hold_a_secret_value(data):
    config.update({"vm_token": TOKEN, "render_server_headers": HEADER_TEXT})
    cfg = config.load()
    view = json.dumps(config.public_view(cfg))
    assert TOKEN not in view and CF_ID not in view and CF_SECRET not in view
    assert config.public_view(cfg)["vm_token"] == {"set": True}
    assert config.public_view(cfg)["render_server_headers"] == {
        "set": True,
        "names": ["CF-Access-Client-Id", "CF-Access-Client-Secret"],
    }
    assert TOKEN not in json.dumps(config.schema())


def test_an_empty_value_clears_a_secret_and_removes_it_from_the_file(data):
    config.update({"vm_token": TOKEN})
    config.update({"vm_token": ""})
    assert config.load().vm_token == ""
    assert TOKEN not in files(data)["secrets.json"]


def test_a_plain_token_in_config_json_still_works_and_is_reported(data):
    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(json.dumps({"vm_token": TOKEN, "gif_quality": "small"}))
    cfg = config.load()
    assert cfg.vm_token == TOKEN and cfg.gif_quality == "small"
    assert any("plain text" in p and TOKEN not in p for p in cfg.problems)


def test_migrate_moves_a_plain_secret_and_keeps_the_other_keys(data):
    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(
        json.dumps({"vm_token": TOKEN, "gif_quality": "small", "extra": 1})
    )
    assert config.migrate() == ["vm_token"]
    saved = files(data)
    assert TOKEN not in saved["config.json"] and TOKEN in saved["secrets.json"]
    assert json.loads(saved["config.json"]) == {"extra": 1, "gif_quality": "small"}
    assert config.migrate() == [] and config.load().problems == ()


def test_saving_a_secret_removes_a_plain_copy_left_in_config_json(data):
    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(json.dumps({"vm_token": "old-token-value-xyz"}))
    config.update({"vm_token": TOKEN})
    assert "old-token-value-xyz" not in files(data)["config.json"]
    assert config.load().vm_token == TOKEN


def test_a_bad_header_is_refused_with_its_name_and_never_its_value(data):
    for text in ("no colon here", "Bad Name: x", f"X: {CF_SECRET}\x00", "X-A: 1\nx-a: 2"):
        with pytest.raises(ToolError) as caught:
            config.update({"render_server_headers": text})
        assert CF_SECRET not in caught.value.message
    assert not (data / "secrets.json").exists()


def test_the_render_server_url_rules():
    check = config.valid_server_url
    assert check("https://render.example.org/") == "https://render.example.org"
    assert check("http://127.0.0.1:8000") == "http://127.0.0.1:8000"
    assert check("http://localhost:8000/base") == "http://localhost:8000/base"
    for bad in (
        "http://render.example.org",
        "https://user:pw@render.example.org",
        "https://render.example.org?a=1",
        "ftp://x",
        "render.example.org",
        "https://",
        " https://x.org",
    ):
        with pytest.raises(ValueError):
            check(bad)


def test_a_server_target_with_no_url_is_a_problem_in_the_load(data):
    config.update({"render_target": "server"})
    assert any("Render server URL is empty" in p for p in config.load().problems)


def test_get_settings_lists_groups_apply_modes_and_masks_secrets(served):
    config.update({"vm_token": TOKEN, "render_server_headers": HEADER_TEXT})
    reply = served.gateway.get("/settings")
    body = reply.json()
    assert reply.status == 200 and TOKEN not in reply.data.decode()
    assert CF_SECRET not in reply.data.decode() and CF_ID not in reply.data.decode()
    assert {g["id"] for g in body["groups"]} == {
        "art98",
        "render",
        "requests",
        "advanced",
    }
    assert "desk" not in {f["key"] for f in body["schema"]}
    by_key = {f["key"]: f for f in body["schema"]}
    assert by_key["vm_token"]["secret"] is True and by_key["art98_dir"]["apply"] == "restart"
    assert by_key["render_target"]["choices"] == ["local", "server"]
    assert body["restart_needed"] == []


def test_put_settings_saves_secrets_apart_and_ignores_the_echoed_marker(served, data):
    reply = served.gateway.put(
        "/settings", {"vm_token": TOKEN, "render_server_headers": HEADER_TEXT}
    )
    assert (
        reply.status == 200
        and TOKEN not in reply.data.decode()
        and CF_SECRET not in reply.data.decode()
    )
    again = served.gateway.put(
        "/settings",
        {
            "vm_token": {"set": True},
            "render_server_headers": {"set": True, "names": ["X"]},
            "gif_quality": "small",
        },
    )
    assert again.status == 200
    assert config.load().vm_token == TOKEN and config.load().gif_quality == "small"
    assert TOKEN not in files(data)["config.json"]


def test_a_non_owner_cannot_read_a_check_or_change_a_setting(served):
    assert (
        served.gateway.put("/settings", {"gif_quality": "small"}, principal="agent-tool").status
        == 403
    )
    assert served.gateway.post("/settings/check", {}, principal="agent-tool").status == 403
    assert served.gateway.post("/restart", {}, principal="agent-tool").status == 403


def test_the_checks_say_in_a_sentence_what_works_and_what_does_not(served, tmp_path, fake_root):
    config.update({"art98_dir": str(tmp_path / "nowhere")})
    body = served.gateway.post("/settings/check", {"only": "checkout"}).json()
    row = body["checks"][0]
    assert row["id"] == "checkout" and row["ok"] is False and "no core/art98" in row["message"]
    config.update({"art98_dir": str(fake_root)})
    row = served.gateway.post("/settings/check", {"only": "checkout"}).json()["checks"][0]
    assert row["ok"] is True and "found in" in row["message"]


def test_the_scenes_settings_are_gone_and_a_saved_old_value_is_ignored(served, tmp_path):
    for key in ("scenes_repo", "scenes_root"):
        with pytest.raises(ToolError) as caught:
            config.update({key: str(tmp_path / "plain")})
        assert "no such setting" in caught.value.message
    assert served.gateway.post("/settings/check", {"only": "scenes_repo"}).status == 400
    ids = {c["id"] for c in served.gateway.post("/settings/check", {}).json()["checks"]}
    assert ids == {"checkout", "vm", "render_server", "requests"}


def test_the_rendering_check_says_which_launcher_it_found(served, monkeypatch, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    row = served.gateway.post("/settings/check", {"only": "render_server"}).json()["checks"][0]
    assert "start with python" in row["message"] and "uv was not found" in row["message"]
    (empty / "uv").write_text("#!/bin/sh\n")
    (empty / "uv").chmod(0o755)
    row = served.gateway.post("/settings/check", {"only": "render_server"}).json()["checks"][0]
    assert "start with uv" in row["message"]


def test_each_check_answers_in_one_sentence_and_keeps_its_facts(served, monkeypatch, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    rows = {r["id"]: r for r in served.gateway.post("/settings/check", {}).json()["checks"]}
    render_row = rows["render_server"]["message"]
    assert render_row == (
        "No render server is set, so renders run on the local VM and start with python "
        "(uv was not found on PATH)."
    )
    for row in rows.values():
        text = row["message"]
        assert text.endswith(".") and re.search(r"[.!?]\s+[A-Z(]", text) is None, text


@pytest.mark.parametrize(
    ("text", "joined"),
    [
        ("The VM is running.", "The VM is running."),
        (
            "The VM state is unknown: no VM token is set. Enter the VM token in the Settings tab.",
            "The VM state is unknown: no VM token is set; enter the VM token in the Settings tab.",
        ),
        (
            "art98 0.2.0 (66f5d71) found in /x. VM checks follow.",
            "art98 0.2.0 (66f5d71) found in /x; VM checks follow.",
        ),
    ],
)
def test_one_sentence_joins_sentences_with_semicolons(text, joined):
    assert settings_check.one_sentence(text) == joined


def test_the_render_server_check_reaches_the_fake_server_and_never_shows_a_header(
    served, fake_server
):
    server = fake_server()
    config.update({"render_server_url": server.url, "render_server_headers": HEADER_TEXT})
    reply = served.gateway.post("/settings/check", {"only": "render_server"})
    row = reply.json()["checks"][0]
    assert row["ok"] is True and "answers" in row["message"]
    assert CF_SECRET not in reply.data.decode()
    assert server.requests[0]["path"] == "/health"
    denied = fake_server("denied")
    config.update({"render_server_url": denied.url})
    row = served.gateway.post("/settings/check", {"only": "render_server"}).json()["checks"][0]
    assert row["ok"] is False and "refused access" in row["message"]


def test_the_status_remembers_the_last_render_server_check_and_lists_running_jobs(
    served, fake_server
):
    first = served.gateway.get("/status").json()
    assert first["server_check"] is None and first["jobs"] == []
    config.update({"render_server_url": fake_server().url})
    served.gateway.post("/settings/check", {"only": "render_server"})
    check = served.gateway.get("/status").json()["server_check"]
    assert check["ok"] is True and check["at"] > 0
    import threading

    hold = threading.Event()
    job = served.backend.ops["push"].start(lambda: hold.wait(5) and {"ok": True})
    running = served.gateway.get("/status").json()["jobs"]
    assert [(j["kind"], j["job"]) for j in running] == [("push", job.id)]
    hold.set()
    job.done.wait(5)
    assert served.gateway.get("/status").json()["jobs"] == []


def test_a_check_with_nothing_to_check_is_not_needed_not_a_failure(served):
    rows = {r["id"]: r for r in served.gateway.post("/settings/check", {}).json()["checks"]}
    assert rows["render_server"]["ok"] is None and "local VM" in rows["render_server"]["message"]
    assert rows["vm"]["ok"] is True  # an idle desk answers as a running VM
    assert set(rows) == set(settings_check.CHECKS)


def test_an_unknown_check_or_extra_key_is_a_400(served):
    assert served.gateway.post("/settings/check", {"only": "everything"}).status == 400
    assert served.gateway.post("/settings/check", {"url": "x"}).status == 400


def test_changing_art98_dir_to_another_checkout_after_one_loaded_asks_for_a_restart(
    served, fake_root, tmp_path
):
    from art98_crew import art98_api

    config.update({"art98_dir": str(fake_root)})
    art98_api.load(config.load())
    assert served.gateway.get("/settings").json()["restart_needed"] == []
    other = tmp_path / "other"
    (other / "core" / "art98").mkdir(parents=True)
    (other / "core" / "art98" / "__init__.py").write_text("")
    reply = served.gateway.put("/settings", {"art98_dir": str(other)})
    assert reply.json()["restart_needed"] == ["art98_dir"]
    assert served.gateway.get("/settings").json()["restart_needed"] == ["art98_dir"]
    config.update({"art98_dir": str(fake_root)})
    assert served.gateway.get("/settings").json()["restart_needed"] == []


def test_restart_stops_the_process_after_the_answer_through_the_injected_exit(served):
    called = []
    served.backend.exit_process = lambda: called.append(1)
    reply = served.gateway.post("/restart", {})
    assert reply.status == 200 and reply.json()["restarting"] is True and called == [1]


def test_the_request_desk_check_says_what_it_can_do_in_one_sentence(served):
    def check() -> dict:
        return served.gateway.post("/settings/check", {"only": "requests"}).json()["checks"][0]

    off = check()
    assert off["id"] == "requests" and off["label"] == "Request desk" and off["ok"] is None
    assert "Requests are off" in off["message"] and "templates found" in off["message"]
    assert "renders are allowed" in off["message"] and "empty queue" in off["message"]
    config.update({"allow_requests": True})
    on = check()
    assert on["ok"] is True and on["message"].startswith("Requests are on;")
    config.update({"allow_render": False})
    assert check()["ok"] is False and "renders are off" in check()["message"]
    assert json.dumps(off).count("\n") == 0 and off["message"].count(". ") == 0


def test_the_last_render_server_check_survives_a_restart_and_goes_stale_when_settings_change(
    served, fake_server
):
    from art98_crew import check_record

    config.update({"render_server_url": fake_server().url, "render_server_headers": HEADER_TEXT})
    served.gateway.post("/settings/check", {"only": "render_server"})
    # A restart makes a new backend: the answer must come from the data folder, not memory.
    saved = check_record.load(config.load())
    assert saved["ok"] is True and saved["stale"] is False
    assert served.gateway.get("/status").json()["server_check"]["stale"] is False
    stored = (paths.data_dir() / check_record.NAME).read_text()
    assert CF_SECRET not in stored and CF_ID not in stored
    config.update({"render_server_headers": "X-Other: changed"})
    assert served.gateway.get("/status").json()["server_check"]["stale"] is True
    config.update({"render_server_headers": HEADER_TEXT})
    assert served.gateway.get("/status").json()["server_check"]["stale"] is False
    config.update({"render_target": "server"})
    assert served.gateway.get("/status").json()["server_check"]["stale"] is True


def test_a_missing_or_damaged_check_record_is_no_record(served):
    from art98_crew import check_record

    assert check_record.load(config.load()) is None
    (paths.data_dir() / check_record.NAME).write_text("{not json")
    assert check_record.load(config.load()) is None
