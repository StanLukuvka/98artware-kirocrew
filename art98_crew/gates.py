"""The gates: render, win32, requests and approval, decided in one place."""

from __future__ import annotations

from .config import Config, setting_label
from .errors import ToolError

TAB = "the Settings tab of the Artware98 page"


def render_allowed(cfg: Config) -> None:
    """Refuse with `disabled` unless the owner turned on `allow_render`.

    A render on the render server needs no `allow_render`: the scene is sent as text and no scene
    Python runs on this PC. Choosing the server and entering its URL is the owner's consent to
    send scenes there; the approval of the exact script still applies to an agent's render.
    """
    if cfg.render_target == "server":
        return
    if not cfg.allow_render:
        raise ToolError(
            "Rendering is off. Ask the owner to turn on "
            f"{setting_label('allow_render')} in {TAB}. A render runs the scene as Python on "
            "their PC.",
            "disabled",
            setting="allow_render",
        )


def live_desktop_missing(cfg: Config) -> bool:
    """Return True when no local VM can be driven: renders go to a server and art98_dir is empty."""
    return cfg.render_target == "server" and not cfg.art98_dir


def win32_allowed(cfg: Config) -> None:
    """Refuse with `disabled` unless the owner turned on `allow_win32`."""
    if not cfg.allow_win32:
        raise ToolError(
            "art98_win32 is off. Ask the owner to turn on "
            f"{setting_label('allow_win32')} in {TAB}.",
            "disabled",
            setting="allow_win32",
        )


def requests_allowed(cfg: Config) -> None:
    """Refuse with `disabled` unless the owner turned on `allow_requests`."""
    if not cfg.allow_requests:
        raise ToolError(
            "Requests are off. Ask the owner to turn on "
            f"{setting_label('allow_requests')} in {TAB}.",
            "disabled",
            setting="allow_requests",
        )


def approval_required(cfg: Config, source: str) -> bool:
    """Return True when a render from `source` needs the owner's approval of the script."""
    return cfg.render_approval == "owner" and source == "tool"
