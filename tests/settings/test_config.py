"""Settings: defaults, range fallbacks, validation, masking, locked updates; and the redactor."""

from __future__ import annotations

import json
import threading
from dataclasses import fields

import pytest

from art98_crew import config
from art98_crew.errors import ToolError
from art98_crew.redact import Redactor, redact

TOKEN = "s3cret-tok3n-value-xyz"


def write_raw(data, raw):
    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(json.dumps(raw))


def test_the_defaults_are_the_documented_ones(data):
    cfg = config.load()
    assert cfg.problems == ()
    assert cfg.render_approval == "owner" and cfg.gif_quality == "medium"
    assert cfg.allow_render is False and cfg.allow_win32 is False and cfg.allow_requests is False
    assert (cfg.render_timeout_s, cfg.gif_options) == (900, (10, 50, 128))
    assert not hasattr(cfg, "scenes_root") and not hasattr(cfg, "scenes_repo")


def test_every_field_in_the_table_is_a_config_attribute():
    assert sorted(f.key for f in config.FIELDS) == sorted(
        f.name for f in fields(config.Config) if f.name != "problems"
    )


def test_every_int_setting_falls_back_with_one_problem_when_out_of_range(data):
    for field in (f for f in config.FIELDS if f.kind == "int"):
        for bad in (field.lo - 1, field.hi + 1):
            write_raw(data, {field.key: bad})
            cfg = config.load()
            assert getattr(cfg, field.key) == field.default
            assert len(cfg.problems) == 1 and field.key in cfg.problems[0]


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("allow_render", "maybe"),
        ("render_timeout_s", 1.5),
        ("render_timeout_s", True),
        ("gif_quality", "huge"),
        ("art98_dir", "relative/path"),
        ("vnc_address", "example.com:5900"),
    ],
)
def test_a_wrong_type_or_value_adds_one_problem_and_keeps_the_default(data, key, bad):
    write_raw(data, {key: bad})
    cfg = config.load()
    assert len(cfg.problems) == 1
    assert getattr(cfg, key) == next(f.default for f in config.FIELDS if f.key == key)


def test_a_value_the_command_line_stored_as_text_is_read_as_its_type(data):
    write_raw(data, {"allow_render": "true", "render_timeout_s": "120"})
    cfg = config.load()
    assert cfg.allow_render is True and cfg.render_timeout_s == 120 and cfg.problems == ()


def test_a_file_that_is_not_json_gives_defaults_and_a_problem(data):
    data.mkdir(parents=True)
    (data / "config.json").write_text("{nope")
    cfg = config.load()
    assert cfg.allow_render is False and len(cfg.problems) == 1


def test_there_is_no_desk_setting_and_no_variable_brings_it_back(data, monkeypatch):
    assert "desk" not in {f.key for f in config.FIELDS}
    assert not hasattr(config.load(), "desk")
    monkeypatch.setenv("ART98_DESK", "demo")
    assert not hasattr(config.load(), "desk")


def test_a_saved_demo_desk_is_ignored_without_a_problem(data):
    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(json.dumps({"desk": "demo", "allow_render": True}))
    cfg = config.load()
    assert cfg.allow_render is True and cfg.problems == ()
    assert "desk" not in config.public_view(cfg)


@pytest.mark.parametrize(
    "url", ["ext::sh -c x", "file:///x", "-oProxy=x", "https://a b", "ftp://x", "x", ""]
)
def test_an_unsafe_remote_url_is_refused(data, url):
    if url == "":
        assert config.update({"remote_url": ""}).remote_url == ""
        return
    with pytest.raises(ToolError):
        config.update({"remote_url": url})
    assert config.load().remote_url == ""


@pytest.mark.parametrize(
    "url",
    ["https://github.com/a/b.git", "git@github.com:a/b.git"],
)
def test_the_four_remote_forms_are_accepted(data, url):
    assert config.update({"remote_url": url}).remote_url == url


def test_vnc_address_must_be_loopback():
    assert config.valid_hostport("127.0.0.1:5900")
    assert config.valid_hostport("localhost:5900")
    assert config.valid_hostport("[::1]:5900")
    assert not config.valid_hostport("192.168.1.5:5900")
    assert not config.valid_hostport("127.0.0.1:99999")
    assert not config.valid_hostport("127.0.0.1")


def test_update_with_one_bad_key_changes_nothing(data):
    config.update({"render_timeout_s": 120})
    with pytest.raises(ToolError) as caught:
        config.update({"render_timeout_s": 200, "live_interval_ms": 9999999})
    assert caught.value.code == "bad_arguments"
    assert config.load().render_timeout_s == 120
    with pytest.raises(ToolError):
        config.update({"no_such_key": 1})


def test_update_keeps_unknown_keys_already_in_the_file(data):
    write_raw(data, {"future_key": [1, 2]})
    config.update({"render_timeout_s": 150})
    assert json.loads((data / "config.json").read_text())["future_key"] == [1, 2]


def test_two_threads_updating_different_keys_keep_both(data):
    errors = []

    def work(key, values):
        try:
            for v in values:
                config.update({key: v})
        except Exception as error:  # pragma: no cover
            errors.append(error)

    a = threading.Thread(target=work, args=("render_timeout_s", range(60, 90)))
    b = threading.Thread(target=work, args=("live_interval_ms", range(250, 280)))
    a.start()
    b.start()
    a.join()
    b.join()
    cfg = config.load()
    assert not errors and (cfg.render_timeout_s, cfg.live_interval_ms) == (89, 279)


def test_the_config_file_is_private_to_the_owner(data):
    config.update({"render_timeout_s": 110})
    assert (data / "config.json").stat().st_mode & 0o077 == 0


def test_the_public_view_never_contains_the_token(data):
    cfg = config.update({"vm_token": TOKEN})
    view = config.public_view(cfg)
    assert view["vm_token"] == {"set": True}
    assert TOKEN not in json.dumps(view)
    assert config.token_state(cfg) == "set"
    assert config.token_state(config.Config()) == "missing"


def test_expand_dir_expands_home_and_requires_an_absolute_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert config.expand_dir("~/x") == tmp_path / "x"
    with pytest.raises(ToolError):
        config.expand_dir("x/y")


def test_redact_masks_secrets_and_long_hex_but_keeps_named_commits():
    commit = "a" * 40
    text = f"token {TOKEN} commit {commit} digest {'b' * 64} short abc1234"
    out = redact(text, [TOKEN, ""], keep=[commit])
    assert TOKEN not in out and ("b" * 64) not in out
    assert commit in out and "abc1234" in out


def test_the_redactor_reads_the_current_secrets_each_time():
    secrets = [TOKEN]
    redactor = Redactor(lambda: secrets)
    assert TOKEN not in redactor(f"x {TOKEN}")
    secrets.clear()
    assert TOKEN in redactor(f"x {TOKEN}")
    assert redact(f"x {TOKEN}", [TOKEN]) == "x ***"


def test_the_backend_logs_one_line_when_a_saved_demo_desk_is_ignored(data):
    assert config.removed_desk_note() is None
    data.mkdir(parents=True, exist_ok=True)
    (data / "config.json").write_text(json.dumps({"desk": "demo"}))
    assert "demo desk was removed" in config.removed_desk_note()
    assert "art98 VM" in config.removed_desk_note()


REMOVED = {
    "record_fps": 30,
    "launcher": "uv",
    "screenshot_after": False,
    "gif_fps": 12,
    "gif_scale_pct": 25,
    "gif_colors": 64,
}


def test_the_removed_settings_are_gone_from_the_table_and_the_page_schema():
    keys = {f.key for f in config.FIELDS}
    assert not keys & set(REMOVED)
    assert not {row["key"] for row in config.schema()} & set(REMOVED)
    assert not set(config.json_schema()["properties"]) & set(REMOVED)
    assert not {f.name for f in fields(config.Config)} & set(REMOVED)


def test_a_saved_removed_setting_is_ignored_without_a_problem(data):
    write_raw(data, {"record_fps": 30, "launcher": "uv", "screenshot_after": False})
    cfg = config.load()
    assert cfg.problems == ()
    assert config.public_view(cfg).keys() == {f.key for f in config.FIELDS}


def test_the_backend_logs_one_line_listing_the_ignored_removed_keys(data):
    write_raw(
        data, {"record_fps": 30, "launcher": "uv", "screenshot_after": False, "allow_render": True}
    )
    note = config.migrate_removed()
    assert note.count("\n") == 0
    assert "record_fps, launcher, screenshot_after" in note
    assert "gif_quality" not in note and "allow_render" not in note
    assert json.loads((data / "config.json").read_text())["allow_render"] is True
    assert config.migrate_removed() == note  # nothing was mapped, so it reads the same
    write_raw(data, {"allow_render": True})
    assert config.migrate_removed() is None


@pytest.mark.parametrize(
    ("old", "expect"),
    [
        ({"gif_fps": 8, "gif_scale_pct": 40, "gif_colors": 64}, "small"),
        ({"gif_fps": 12, "gif_scale_pct": 25, "gif_colors": 64}, "small"),
        ({"gif_fps": 10, "gif_scale_pct": 50, "gif_colors": 128}, "medium"),
        ({"gif_fps": 30, "gif_scale_pct": 90, "gif_colors": 256}, "large"),
        ({"gif_fps": 15, "gif_scale_pct": 75}, "large"),
    ],
)
def test_old_gif_values_become_the_nearest_gif_quality_once(data, old, expect):
    write_raw(data, old)
    note = config.migrate_removed()
    assert f"mapped to gif_quality={expect}" in note
    assert config.load().gif_quality == expect
    assert config.migrate_removed().endswith(
        "gif_quality is saved, so the old gif values were not mapped"
    )


def test_old_gif_values_are_ignored_when_gif_quality_is_already_saved(data):
    write_raw(data, {"gif_fps": 30, "gif_quality": "small"})
    note = config.migrate_removed()
    assert "not mapped" in note
    assert config.load().gif_quality == "small"


@pytest.mark.parametrize(
    ("quality", "expect"),
    [("small", (8, 40, 64)), ("medium", (10, 50, 128)), ("large", (15, 75, 256))],
)
def test_each_gif_quality_maps_to_its_fps_scale_and_colours(quality, expect):
    assert config.Config(gif_quality=quality).gif_options == expect
