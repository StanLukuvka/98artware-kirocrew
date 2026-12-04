"""Settings: one table, a safe load, a masked view, a locked update, and secrets kept apart."""

from __future__ import annotations

import contextlib
import dataclasses
import fcntl
import ipaddress
import json
import math
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from . import paths
from .errors import ToolError

SECRET_KINDS = ("secret", "headers")
GROUPS = (
    ("art98", "The VM and art98"),
    ("render", "Rendering"),
    ("requests", "Request desk"),
    ("advanced", "Advanced"),
)
# GIF presets as (fps, scale percent, colours).
GIF_PRESETS = {
    "small": (8, 40, 64),
    "medium": (10, 50, 128),
    "large": (15, 75, 256),
    "request": (10, 50, 64),  # the Request desk's fixed GIF options; not a choice for the owner
}
REMOVED_KEYS = (
    "record_fps",
    "launcher",
    "screenshot_after",
    "gif_fps",
    "gif_scale_pct",
    "gif_colors",
    "scenes_root",
    "scenes_repo",
)


@dataclass(frozen=True)
class Field:
    """One setting: key, kind, default and the range or choices it accepts."""

    key: str
    kind: str  # str, secret, bool, int, enum, dir, url, hostport
    default: Any
    lo: int | None = None
    hi: int | None = None
    choices: tuple[str, ...] = ()
    doc: str = ""
    label: str = ""  # the plain name the page shows before the key
    group: str = "art98"  # which block of the Settings tab shows it
    apply: str = "now"  # now, page (next page load) or restart (see `restart_needed`)
    fold: str = ""  # the title of a collapsed part of the group that holds this setting

    @property
    def secret(self) -> bool:
        """True for a value kept in the secrets file and never shown."""
        return self.kind in SECRET_KINDS


FIELDS: tuple[Field, ...] = (
    Field(
        "art98_dir",
        "dir",
        "",
        doc="The art98 checkout (the folder with core/art98).",
        label="art98 checkout",
        apply="restart",
    ),
    Field(
        "vm_token",
        "secret",
        "",
        doc="The VM token; leave it empty to keep the one that is set.",
        label="VM token",
    ),
    Field(
        "allow_win32",
        "bool",
        False,
        doc="Lets an agent call Win32 functions in the guest.",
        label="Allow Win32 calls",
    ),
    Field(
        "allow_render",
        "bool",
        False,
        doc="Lets renders run on this PC, as Python and not in a sandbox.",
        label="Allow renders on this PC",
        group="render",
    ),
    Field(
        "render_approval",
        "enum",
        "owner",
        choices=("owner", "off"),
        doc="`owner` asks you to approve an agent's exact script; `off` skips the check.",
        label="Render approval",
        group="render",
    ),
    Field(
        "render_target",
        "enum",
        "local",
        choices=("local", "server"),
        doc="Where a render runs: the VM on this PC, or the render server.",
        label="Render target",
        group="render",
    ),
    Field(
        "render_server_url",
        "serverurl",
        "",
        doc="An https address (http only for localhost), with no user name or password.",
        label="Render server URL",
        group="render",
    ),
    Field(
        "render_server_headers",
        "headers",
        (),
        doc="One `Name: value` per line, for example Cloudflare Access.",
        label="Render server headers",
        group="render",
    ),
    Field(
        "render_timeout_s",
        "int",
        900,
        60,
        3600,
        doc="Render time limit in seconds.",
        label="Render time limit (s)",
        group="render",
    ),
    Field(
        "gif_quality",
        "enum",
        "medium",
        choices=("small", "medium", "large"),
        doc="GIF size and detail: small 8 fps 40 %, medium 10 fps 50 %, large 15 fps 75 %.",
        label="GIF quality",
        group="render",
    ),
    Field(
        "live_interval_ms",
        "int",
        1000,
        250,
        10000,
        doc="How often the screenshot live view refreshes, in ms.",
        label="Live view refresh (ms)",
        apply="page",
    ),
    Field(
        "vnc_address",
        "hostport",
        "",
        doc="Loopback host:port that overrides art98's VNC.",
        label="VNC address",
    ),
    Field(
        "remote_url",
        "url",
        "",
        doc="Sync with a git remote: the remote the Push button sends versions to.",
        label="Sync with a git remote",
        group="advanced",
    ),
    Field(
        "allow_requests",
        "bool",
        False,
        doc="Lets the Request desk render the fixed templates.",
        label="Allow requests",
        group="requests",
    ),
    Field(
        "request_queue_max",
        "int",
        5,
        1,
        20,
        doc="Requests waiting or running.",
        label="Queue length",
        group="requests",
        fold="Limits",
    ),
    Field(
        "request_per_hour",
        "int",
        20,
        1,
        200,
        doc="All requests per hour.",
        label="Requests per hour",
        group="requests",
        fold="Limits",
    ),
    Field(
        "request_per_requester_hour",
        "int",
        4,
        1,
        50,
        doc="One requester per hour.",
        label="Per requester per hour",
        group="requests",
        fold="Limits",
    ),
    Field(
        "request_timeout_s",
        "int",
        180,
        60,
        600,
        doc="Time limit for one request render, in seconds.",
        label="Request time limit (s)",
        group="requests",
        fold="Limits",
    ),
    Field(
        "client_dir",
        "dir",
        "",
        doc="Only needed when art98.toml is not in the art98 checkout.",
        label="Client folder",
        group="advanced",
        fold="Advanced",
    ),
)
BY_KEY = {f.key: f for f in FIELDS}


@dataclass(frozen=True)
class Config:
    """The settings as read, with defaults for anything missing or wrong, and `problems`."""

    art98_dir: str = ""
    vm_token: str = ""
    allow_win32: bool = False
    allow_render: bool = False
    render_approval: str = "owner"
    render_target: str = "local"
    render_server_url: str = ""
    render_server_headers: tuple[tuple[str, str], ...] = ()
    render_timeout_s: int = 900
    gif_quality: str = "medium"
    live_interval_ms: int = 1000
    vnc_address: str = ""
    remote_url: str = ""
    allow_requests: bool = False
    request_queue_max: int = 5
    request_per_hour: int = 20
    request_per_requester_hour: int = 4
    request_timeout_s: int = 180
    client_dir: str = ""
    problems: tuple[str, ...] = ()

    @property
    def gif_options(self) -> tuple[int, int, int]:
        """Return (fps, scale percent, colours) of the chosen GIF quality."""
        return GIF_PRESETS.get(self.gif_quality, GIF_PRESETS["medium"])

    def secret_values(self) -> list[str]:
        """Return every secret value (the token, each header value) for redaction."""
        return [self.vm_token, *(value for _name, value in self.render_server_headers)]


def secret_values(cfg: Config) -> list[str]:
    """Return `cfg`'s secret values; a function so a Redactor can be built with `load` at hand."""
    return cfg.secret_values()


def expand_dir(value: str) -> Path:
    """Expand `~` and require an absolute folder path."""
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ToolError(f"{value!r} is not an absolute folder path.", "bad_arguments")
    return path


def valid_remote_url(value: str) -> bool:
    """Accept https://, ssh://, git@host:path or an absolute local path; refuse anything else."""
    if not value or value != value.strip() or value.startswith("-"):
        return False
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        return False
    if "::" in value.split("/", 1)[0] and "://" not in value:
        return False  # ext::, fd:: and the like
    if value.startswith(("https://", "ssh://")):
        return len(value.split("://", 1)[1]) > 0
    if re.fullmatch(r"git@[A-Za-z0-9.-]+:[^\s:][^\s]*", value):
        return True
    return value.startswith("/") and "://" not in value


def valid_hostport(value: str) -> bool:
    """Accept `host:port` where the host is localhost, 127.0.0.0/8 or ::1."""
    match = re.fullmatch(r"(\[[0-9a-fA-F:]+\]|[^:\s]+):(\d{1,5})", value)
    if not match or not 1 <= int(match.group(2)) <= 65535:
        return False
    host = match.group(1).strip("[]")
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def valid_server_url(value: str) -> str:
    """Return the render server URL cleaned (no trailing `/`), or raise ValueError.

    `https://` for any host; `http://` only for localhost or a loopback address, because the
    headers travel with every request and must not cross a network unencrypted.
    """
    text = value.strip()
    if text != value or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in text):
        raise ValueError("must not contain spaces or control characters")
    try:
        parts = urlsplit(text)
        host = parts.hostname or ""
        parts.port  # noqa: B018 - raises ValueError for a bad port
    except ValueError:
        raise ValueError("must be a URL such as https://host") from None
    if parts.scheme not in ("http", "https") or not host:
        raise ValueError("must be a URL such as https://host")
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise ValueError("must not contain a user name or password (use the headers setting)")
    if parts.query or parts.fragment:
        raise ValueError("must not contain ? or #")
    if parts.scheme == "http":
        loopback = host == "localhost"
        with contextlib.suppress(ValueError):
            loopback = loopback or ipaddress.ip_address(host).is_loopback
        if not loopback:
            raise ValueError("must start with https:// (http is for localhost only)")
    return text.rstrip("/")


HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]{1,64}")
MAX_HEADERS = 16
MAX_HEADER_VALUE = 4096


def parse_headers(value: Any) -> tuple[tuple[str, str], ...]:
    """Return `((name, value), ...)` from `Name: value` lines or an object; raise ValueError.

    The messages name a header or a line number, never a value.
    """
    if isinstance(value, dict):
        pairs = list(value.items())
    elif isinstance(value, (list, tuple)):
        pairs = [
            tuple(item) for item in value if isinstance(item, (list, tuple)) and len(item) == 2
        ]
        if len(pairs) != len(value):
            raise ValueError("must be lines of Name: value")
    elif isinstance(value, str):
        pairs = []
        for number, line in enumerate(value.splitlines(), 1):
            if not line.strip():
                continue
            name, colon, rest = line.partition(":")
            if not colon:
                raise ValueError(f"line {number} is not Name: value")
            pairs.append((name.strip(), rest.strip()))
    else:
        raise ValueError("must be lines of Name: value")
    if len(pairs) > MAX_HEADERS:
        raise ValueError(f"at most {MAX_HEADERS} headers")
    seen: set[str] = set()
    for name, text in pairs:
        if not isinstance(name, str) or not isinstance(text, str):
            raise ValueError("a header name and value are text")
        if not HEADER_NAME.fullmatch(name):
            raise ValueError("a header name is letters, digits and - (at most 64)")
        if name.lower() in seen:
            raise ValueError(f"the header {name} is given twice")
        seen.add(name.lower())
        if not text or len(text) > MAX_HEADER_VALUE:
            raise ValueError(f"the value of {name} must be 1 to {MAX_HEADER_VALUE} characters")
        if any(ord(c) < 32 or ord(c) == 127 for c in text):
            raise ValueError(f"the value of {name} has a control character (a trailing newline?)")
        try:
            text.encode("latin-1")
        except UnicodeEncodeError:
            raise ValueError(f"the value of {name} has a character outside latin-1") from None
    return tuple(pairs)


def _check(field: Field, value: Any) -> Any:
    """Return the cleaned value or raise ValueError with a short reason."""
    kind = field.kind
    if kind in ("bool", "int") and isinstance(value, str):
        text = value.strip().lower()
        if kind == "bool" and text in ("true", "false"):
            value = text == "true"
        elif kind == "int" and re.fullmatch(r"-?\d+", text):
            value = int(text)
    if kind == "bool":
        if not isinstance(value, bool):
            raise ValueError("must be true or false")
        return value
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("must be a whole number")
        if not field.lo <= value <= field.hi:
            raise ValueError(f"must be between {field.lo} and {field.hi}")
        return value
    if kind == "headers":
        return parse_headers(value)
    if not isinstance(value, str):
        raise ValueError("must be text")
    if kind == "serverurl":
        return valid_server_url(value) if value else ""
    if kind == "enum":
        if value not in field.choices:
            raise ValueError("must be one of " + ", ".join(field.choices))
    elif kind == "dir":
        if value and not Path(value).expanduser().is_absolute():
            raise ValueError("must be an absolute folder (or start with ~)")
    elif kind == "url":
        if value and not valid_remote_url(value):
            raise ValueError("must be https://, ssh://, git@host:path or an absolute path")
    elif kind == "hostport" and value and not valid_hostport(value):
        raise ValueError("must be host:port with a loopback host")
    return value


def config_path() -> Path:
    """Return the path of `config.json` in the data folder."""
    return paths.data_dir() / "config.json"


def secrets_path() -> Path:
    """Return the path of `secrets.json`, the only file that holds a secret setting."""
    return paths.data_dir() / "secrets.json"


def _read_json(path: Path, what: str) -> tuple[dict, list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}, []
    except OSError as error:
        return {}, [f"{what} cannot be read ({type(error).__name__}); using defaults"]
    try:
        data = json.loads(text)
    except ValueError:
        return {}, [f"{what} is not valid JSON; using defaults"]
    if not isinstance(data, dict):
        return {}, [f"{what} is not an object; using defaults"]
    return data, []


def _read_raw() -> tuple[dict, list[str]]:
    return _read_json(config_path(), "config.json")


def _read_secrets() -> tuple[dict, list[str]]:
    return _read_json(secrets_path(), "secrets.json")


def _secret_keys() -> tuple[str, ...]:
    return tuple(f.key for f in FIELDS if f.secret)


def _write_private(path: Path, data: dict) -> None:
    """Write JSON atomically; a secrets file is made mode 0600 before any byte goes in."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def load() -> Config:
    """Read settings with defaults; a bad value falls back and adds one entry to `problems`.

    A secret comes from `secrets.json`. A plain copy still in `config.json` (set with
    `kirocrew app config ... set`) is used too, and reported until it is moved.
    """
    raw, problems = _read_raw()
    secret, more = _read_secrets()
    problems += more
    values: dict[str, Any] = {}
    for field in FIELDS:
        if field.secret and field.key in secret:
            source = secret
        elif field.key in raw:
            source = raw
            if field.secret:
                problems.append(
                    f"{field.key} is stored in config.json in plain text; "
                    "save it again in Settings to move it to the secrets file"
                )
        else:
            continue
        try:
            values[field.key] = _check(field, source[field.key])
        except ValueError as error:
            problems.append(f"{field.key} {error}; using the default")
    cfg = Config(**values)
    extra = []
    if cfg.render_target == "server" and not cfg.render_server_url:
        extra.append("Render target is server but Render server URL is empty; renders will fail")
    return dataclasses.replace(cfg, problems=tuple([*problems, *extra]))


def public_view(cfg: Config) -> dict[str, Any]:
    """Return every setting for display. A secret is `{"set": bool}`, never its value.

    The render server headers also list their names (not their values).
    """
    view: dict[str, Any] = {}
    for field in fields(cfg):
        if field.name == "problems":
            continue
        value = getattr(cfg, field.name)
        spec = BY_KEY[field.name]
        if spec.kind == "headers":
            view[field.name] = {"set": bool(value), "names": [name for name, _ in value]}
        elif spec.secret:
            view[field.name] = {"set": bool(value)}
        else:
            view[field.name] = value
    return view


def schema() -> list[dict[str, Any]]:
    """Return the settings table as the page and `setup.configSchema` use it."""
    groups = dict(GROUPS)
    return [
        {
            "key": f.key,
            "kind": f.kind,
            "default": list(f.default) if isinstance(f.default, tuple) else f.default,
            "lo": f.lo,
            "hi": f.hi,
            "choices": list(f.choices),
            "doc": f.doc,
            "label": f.label,
            "group": f.group,
            "group_label": groups[f.group],
            "apply": f.apply,
            "fold": f.fold,
            "secret": f.secret,
        }
        for f in FIELDS
    ]


def json_schema() -> dict[str, Any]:
    """Return the settings as a JSON Schema object, for `setup.configSchema` in app.json.

    A secret has `writeOnly` and no default: Crew's config file never holds it.
    """
    props: dict[str, Any] = {}
    for f in FIELDS:
        kind = {"bool": "boolean", "int": "integer"}.get(f.kind, "string")
        entry: dict[str, Any] = {"type": kind, "description": f.doc}
        if f.secret:
            entry["writeOnly"] = True
        else:
            entry["default"] = f.default
        if f.choices:
            entry["enum"] = list(f.choices)
        if f.lo is not None:
            entry["minimum"], entry["maximum"] = f.lo, f.hi
        props[f.key] = entry
    return {"type": "object", "additionalProperties": True, "properties": props}


def token_state(cfg: Config) -> str:
    """Return `set` when `vm_token` is configured, else `missing`."""
    return "set" if cfg.vm_token else "missing"


@contextmanager
def _locked() -> Iterator[None]:
    lock = config_path().with_name("config.json.lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "a+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def update(changes: dict[str, Any]) -> Config:
    """Apply `changes` all or nothing, under the config lock, keeping unknown keys.

    A secret goes to `secrets.json` (and is removed from `config.json` if a plain copy is
    there). An empty value clears a secret.
    """
    if not isinstance(changes, dict):
        raise ToolError("settings must be an object", "bad_arguments")
    cleaned: dict[str, Any] = {}
    errors: list[str] = []
    for key, value in changes.items():
        field = BY_KEY.get(key)
        if field is None:
            errors.append(f"{key}: no such setting")
            continue
        try:
            if field.secret and value in (None, "", {}, []):
                cleaned[key] = None  # clear
            else:
                cleaned[key] = _check(field, value)
        except ValueError as error:
            errors.append(f"{key} {error}")
    if errors:
        raise ToolError("; ".join(errors), "bad_arguments")
    with _locked():
        raw, _ = _read_raw()
        secret, _ = _read_secrets()
        for key, value in cleaned.items():
            if BY_KEY[key].secret:
                raw.pop(key, None)
                if value is None:
                    secret.pop(key, None)
                elif BY_KEY[key].kind == "headers":
                    secret[key] = dict(value)
                else:
                    secret[key] = value
            else:
                raw[key] = value
        if any(BY_KEY[k].secret for k in cleaned):
            _write_private(secrets_path(), secret)
        _write_private(config_path(), raw)
    return load()


def setting_label(key: str) -> str:
    """Return the plain name the Settings tab shows for a setting (the key when it has none)."""
    for field in FIELDS:
        if field.key == key:
            return field.label or key
    return key


REMOVED_DESK_NOTE = (
    "the demo desk was removed; the app now uses the art98 VM (saved desk setting ignored)"
)


def removed_desk_note() -> str | None:
    """Return the one-line log note when `config.json` still holds `"desk": "demo"`, else None."""
    raw, _ = _read_raw()
    return REMOVED_DESK_NOTE if raw.get("desk") == "demo" else None


def migrate() -> list[str]:
    """Move a secret found in `config.json` into `secrets.json`; return the keys moved."""
    moved: list[str] = []
    with _locked():
        raw, _ = _read_raw()
        secret, _ = _read_secrets()
        for key in _secret_keys():
            if key not in raw:
                continue
            field = BY_KEY[key]
            if key not in secret:
                try:
                    value = _check(field, raw[key])
                except ValueError:
                    continue
                if value:
                    secret[key] = dict(value) if field.kind == "headers" else value
            raw.pop(key)
            moved.append(key)
        if moved:
            _write_private(secrets_path(), secret)
            _write_private(config_path(), raw)
    return moved


def nearest_gif_quality(fps: Any, scale_pct: Any, colors: Any) -> str:
    """Return the preset closest to old gif_* values; a missing one counts as medium."""
    medium = GIF_PRESETS["medium"]
    given = [
        v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else medium[i]
        for i, v in enumerate((fps, scale_pct, colors))
    ]

    def distance(name: str) -> float:
        return sum(abs(math.log(g / p)) for g, p in zip(given, GIF_PRESETS[name], strict=True))

    return min(("small", "medium", "large"), key=distance)


def legacy_scenes_settings() -> dict[str, str]:
    """Return the saved `scenes_root` and `scenes_repo` of the removed settings, when present."""
    raw, _ = _read_raw()
    return {k: raw[k] for k in ("scenes_root", "scenes_repo") if isinstance(raw.get(k), str)}


def migrate_removed() -> str | None:
    """Handle saved values of removed settings; return the one log line, or None.

    The values are ignored. Saved gif_fps, gif_scale_pct or gif_colors are turned into the nearest
    gif_quality once, and only when gif_quality is not saved.
    """
    with _locked():
        raw, _ = _read_raw()
        found = [key for key in REMOVED_KEYS if key in raw]
        if not found:
            return None
        note = "ignored saved settings that no longer exist: " + ", ".join(found)
        old = [raw.get(k) for k in ("gif_fps", "gif_scale_pct", "gif_colors")]
        if any(k in raw for k in ("gif_fps", "gif_scale_pct", "gif_colors")):
            if "gif_quality" in raw:
                note += "; gif_quality is saved, so the old gif values were not mapped"
            else:
                quality = nearest_gif_quality(*old)
                raw["gif_quality"] = quality
                _write_private(config_path(), raw)
                note += f"; the old gif values were mapped to gif_quality={quality}"
    return note
