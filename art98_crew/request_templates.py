"""The four fixed request templates: their fields, the validators and the private scene copy."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from . import paths
from .errors import ToolError

TICKET = re.compile(r"q-[0-9]{1,12}-[0-9]{1,9}-[0-9]{1,9}")
EXPRESSION = re.compile(r"[0-9]{1,6}([+\-*/][0-9]{1,6}){0,3}")
EXPRESSION_MAX = 24
REQUESTER_MAX = 60
FIELDS_LINE = (
    'FIELDS = json.loads(Path(__file__).with_name("fields.json").read_text(encoding="utf-8"))'
)
BACKDROPS = ("teal", "navy", "grey", "maroon", "olive", "black")
ICONS = ("info", "warning", "error", "question")
BUTTONS = ("ok", "yes-no")
SHAPES = ("smiley", "heart", "house", "star")
COLOURS = ("red", "blue", "green", "black", "yellow", "purple")


@dataclass(frozen=True)
class Field:
    """One field of a template: free text, a fixed choice or a short sum."""

    name: str
    kind: str  # text, choice or expression
    help: str
    maximum: int = 0
    choices: tuple[str, ...] = ()

    def describe(self) -> dict:
        """Return the field as the templates tool shows it."""
        out: dict = {"name": self.name, "kind": self.kind, "help": self.help}
        if self.kind == "text":
            out["min_length"], out["max_length"] = 1, self.maximum
        if self.kind == "choice":
            out["choices"] = list(self.choices)
        if self.kind == "expression":
            out["max_length"] = EXPRESSION_MAX
        return out


@dataclass(frozen=True)
class Template:
    """A template: its id, a title, what happens, and its fields."""

    id: str
    title: str
    what: str
    fields: tuple[Field, ...]

    def describe(self) -> dict:
        """Return the template as the templates tool shows it."""
        return {
            "id": self.id,
            "title": self.title,
            "what": self.what,
            "fields": [f.describe() for f in self.fields],
        }


TEMPLATES: dict[str, Template] = {
    t.id: t
    for t in (
        Template(
            "notepad-says",
            "Notepad says",
            "Notepad opens on a coloured desktop and types one line of text.",
            (
                Field("text", "text", "The line to type: printable ASCII, one line.", 120),
                Field("backdrop", "choice", "The desktop colour.", 0, BACKDROPS),
            ),
        ),
        Template(
            "message-box",
            "Message box",
            "A Windows 98 message box appears and a button is pressed.",
            (
                Field("title", "text", "The title bar text.", 40),
                Field("message", "text", "The line in the box.", 120),
                Field("icon", "choice", "The icon.", 0, ICONS),
                Field("buttons", "choice", "ok, or yes-no (Yes is pressed).", 0, BUTTONS),
            ),
        ),
        Template(
            "calculator",
            "Calculator",
            "Calculator opens and works out a short sum.",
            (
                Field(
                    "expression",
                    "expression",
                    "Whole numbers of up to 6 digits joined by + - * /, at most 3 operators.",
                ),
            ),
        ),
        Template(
            "paint-doodle",
            "Paint doodle",
            "Paint draws one fixed shape in one colour.",
            (
                Field("shape", "choice", "The shape.", 0, SHAPES),
                Field("colour", "choice", "The ink colour.", 0, COLOURS),
            ),
        ),
    )
}


def _bad(message: str) -> ToolError:
    return ToolError(message, "bad_fields")


def _printable(value: str) -> bool:
    return all(0x20 <= ord(c) <= 0x7E for c in value)


def _check(field: Field, value: object) -> str:
    """Return the value when it fits the field; refuse without repeating the value."""
    if not isinstance(value, str):
        raise _bad(f"{field.name} must be text.")
    if field.kind == "choice":
        if value not in field.choices:
            raise _bad(f"{field.name} is one of {', '.join(field.choices)}.")
        return value
    if field.kind == "expression":
        if len(value) > EXPRESSION_MAX or not EXPRESSION.fullmatch(value):
            raise _bad(
                f"{field.name} is whole numbers of up to 6 digits joined by + - * /, "
                f"at most 3 operators and {EXPRESSION_MAX} characters."
            )
        return value
    if not 1 <= len(value) <= field.maximum:
        raise _bad(f"{field.name} is 1 to {field.maximum} characters.")
    if not _printable(value):
        raise _bad(f"{field.name} may hold only printable ASCII characters (no tab, no accents).")
    if value != value.strip(" "):
        raise _bad(f"{field.name} has no space at its start or end.")
    return value


def template(template_id: object) -> Template:
    """Return a template by id, or refuse with `unknown_template`."""
    found = TEMPLATES.get(template_id) if isinstance(template_id, str) else None
    if found is None:
        raise ToolError(
            f"There is no template like that. The templates are {', '.join(TEMPLATES)}.",
            "unknown_template",
        )
    return found


def validate(template_id: object, fields: object) -> dict[str, str]:
    """Return the fields in template order when they fit exactly, else refuse with `bad_fields`."""
    wanted = template(template_id)
    if not isinstance(fields, dict):
        raise _bad("fields is an object with one entry per field of the template.")
    names = [f.name for f in wanted.fields]
    extra = sorted(str(k)[:30] for k in fields if k not in names)
    if extra:
        raise _bad(f"{wanted.id} has no field {extra[0]!r}. Its fields are {', '.join(names)}.")
    missing = [n for n in names if n not in fields]
    if missing:
        raise _bad(f"{wanted.id} needs the field {missing[0]}. Its fields are {', '.join(names)}.")
    return {f.name: _check(f, fields[f.name]) for f in wanted.fields}


def requester_name(value: object) -> str:
    """Return the requester's name, or refuse: printable ASCII, 1 to 60 characters."""
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= REQUESTER_MAX
        or not _printable(value)
        or value != value.strip(" ")
    ):
        raise ToolError(
            f"requester is 1 to {REQUESTER_MAX} printable ASCII characters.", "bad_arguments"
        )
    return value


def digest(fields: dict[str, str]) -> str:
    """Return the sha256 of the canonical JSON of the fields."""
    text = json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def catalogue() -> list[dict]:
    """Return every template with its fields, for the templates tool."""
    return [t.describe() for t in TEMPLATES.values()]


def help_text() -> str:
    """Return the text of the `templates` help topic."""
    lines = [
        "The Request desk fills one of four fixed templates with what the requester wrote.",
        "Call art98_request_scene with template, fields (an object) and requester. You write no "
        "scene and no code. Put only the requester's own words into the fields, unchanged. If "
        "they do not fit, say which limit and stop.",
        "",
    ]
    for item in catalogue():
        lines.append(f"{item['id']}: {item['what']}")
        for field in item["fields"]:
            detail = (
                f"one of {', '.join(field['choices'])}"
                if field["kind"] == "choice"
                else f"at most {field['max_length']} characters"
            )
            lines.append(f"  {field['name']}: {field['help']} ({detail})")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def template_file(template_id: str) -> Path:
    """Return the path of the app's own scene file for a template."""
    return paths.app_root() / "templates" / f"{template(template_id).id}.py"


def scene_text(template_id: str, fields: dict[str, str], embed: bool) -> bytes:
    """Return the scene file to run: the template's bytes, or with `embed` the one line that reads
    fields.json swapped for the fields as a JSON string literal (a render server takes one file).
    """
    source = template_file(template_id).read_bytes()
    if not embed:
        return source
    text = source.decode("utf-8")
    if text.count(FIELDS_LINE) != 1:
        raise ToolError("The template does not have its one fields line.", "internal")
    literal = json.dumps(json.dumps(fields, sort_keys=True), ensure_ascii=True)
    return text.replace(FIELDS_LINE, f"FIELDS = json.loads({literal})").encode("utf-8")


def render_template(
    template_id: str, fields: dict[str, str], ticket: str, embed: bool = False
) -> dict[str, Path]:
    """Make `requests/<ticket>/` with `scene.py` and `fields.json`; return the three paths."""
    if not TICKET.fullmatch(ticket):
        raise ToolError("That is not a request ticket.", "bad_arguments")
    fields = validate(template_id, fields)
    folder = paths.data_dir() / "requests" / ticket
    folder.mkdir(parents=True, exist_ok=False)
    try:
        scene = folder / "scene.py"
        scene.write_bytes(scene_text(template_id, fields, embed))
        data = folder / "fields.json"
        data.write_text(json.dumps(fields, ensure_ascii=True), encoding="utf-8")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {"folder": folder, "scene": scene, "fields": data}
