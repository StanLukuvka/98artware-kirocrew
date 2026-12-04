"""`art98_help`: the text of a skill, so a worker without the skills still has the instructions."""

from __future__ import annotations

from . import paths, request_templates
from .errors import ToolError

TOPICS = ("scenes", "desktop", "studio", "setup")
TEMPLATES_TOPIC = "templates"  # not a skill: the Request desk's templates, from the code


def skill_body(topic: object) -> str:
    """Return a skill's body without its front matter, with its reference.md after it."""
    if topic not in TOPICS:
        raise ToolError(f"topic is one of {', '.join(TOPICS)}.", "bad_arguments")
    path = paths.app_root() / "skills" / f"art98-{topic}" / "SKILL.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise ToolError(f"The {topic} skill is not installed.", "not_found") from None
    if text.startswith("---\n"):
        _, _, text = text[4:].partition("\n---\n")
    text = text.lstrip("\n")
    reference = path.with_name("reference.md")
    if reference.is_file():
        text = text.rstrip("\n") + "\n\n" + reference.read_text(encoding="utf-8")
    return text


def art98_help(topic: object) -> dict:
    """Return `{topic, text}` for a skill topic or for `templates`."""
    if topic == TEMPLATES_TOPIC:
        return {"topic": topic, "text": request_templates.help_text()}
    return {"topic": topic, "text": skill_body(topic)}
