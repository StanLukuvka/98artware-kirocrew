"""Static checks of the page's files: imports, CSS, safe DOM use, buttons and routes."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from art98_crew import routes
from art98_crew.config import Config

ROOT = Path(__file__).resolve().parents[2]


UI = ROOT / "ui"


FONT_STACK = '"MS Sans Serif", Tahoma, "Microsoft Sans Serif", Arial, sans-serif'


IMPORT = re.compile(r"""(?:from\s+|import\s*\(\s*|import\s+)["']([^"']+)["']""")


def modules() -> list[Path]:
    """Every .mjs file under ui/ except the node tests."""
    return sorted(p for p in UI.rglob("*.mjs") if "test" not in p.relative_to(UI).parts)


def source(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", text)


def call_texts(text: str, opener: str) -> list[str]:
    """Return the full text of every call that starts with `opener` (balanced parentheses)."""
    found = []
    start = text.find(opener)
    while start != -1:
        depth, i, quote = 0, start + opener.index("("), ""
        while i < len(text):
            char = text[i]
            if quote:
                if char == "\\":
                    i += 1
                elif char == quote:
                    quote = ""
            elif char in "\"'`":
                quote = char
            elif char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        found.append(text[start : i + 1])
        start = text.find(opener, start + 1)
    return found


def drop_props(call: str) -> str:
    """Return the call without its first `{...}` argument, to look at what is left (children)."""
    open_at = call.find("{")
    if open_at == -1:
        return call
    depth, i, quote = 0, open_at, ""
    while i < len(call):
        char = call[i]
        if quote:
            if char == "\\":
                i += 1
            elif char == quote:
                quote = ""
        elif char in "\"'`":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    return call[:open_at] + call[i + 1 :]


def test_there_are_modules_to_check():
    names = {p.name for p in modules()}
    assert {"h.mjs", "api.mjs", "win98.mjs", "live.mjs", "format.mjs"} <= names


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_every_module_passes_node_check():
    for path in [*modules(), *sorted((UI / "test").glob("*.mjs"))]:
        done = subprocess.run(
            ["node", "--check", str(path)], capture_output=True, text=True, timeout=60, check=False
        )
        assert done.returncode == 0, f"{path.name}: {done.stderr}"


def test_every_relative_import_resolves_to_a_file():
    for path in [*modules(), *sorted((UI / "test").glob("*.mjs"))]:
        for target in IMPORT.findall(strip_comments(source(path))):
            if target.startswith((".", "/")):
                assert target.startswith("."), f"{path.name} imports an absolute path {target}"
                assert (path.parent / target).resolve().is_file(), f"{path.name}: {target}"


def test_modules_read_react_and_the_sdk_only_from_the_hosts_import_map():
    for path in modules():
        for target in IMPORT.findall(strip_comments(source(path))):
            assert target.startswith("."), f"{path.name} imports {target} (no bare specifiers)"
    holder = source(UI / "lib" / "h.mjs")
    assert "window.__kirocrew_modules" in holder
    assert '"@kirocrew/app-sdk"' in holder and "modules.react" in holder
    for path in modules():
        if path.name != "h.mjs":
            assert "__kirocrew_modules" not in source(path), path.name


def test_no_module_writes_html_or_runs_a_string_or_calls_fetch_itself():
    banned = ("innerHTML", "dangerouslySetInnerHTML", "outerHTML", "insertAdjacentHTML")
    for path in [*modules(), *sorted((UI / "test").glob("*.mjs"))]:
        text = strip_comments(source(path))
        for word in banned:
            assert word not in text, f"{path.name} uses {word}"
        assert not re.search(r"\beval\s*\(|new\s+Function\s*\(|document\.write", text), path.name
        if path.parent.name != "test":
            assert not re.search(r"\bfetch\s*\(", text), f"{path.name} calls fetch"


def test_every_backend_path_the_ui_names_goes_through_the_one_prefix():
    assert 'export const BASE = "/apps/art98/api"' in source(UI / "lib" / "api.mjs")
    pattern = re.compile(r"""\bapi\.(?:get|post|put|raw|blobUrl)\(\s*([`"'])([^`"']*)""")
    seen = 0
    for path in modules():
        for _, target in pattern.findall(strip_comments(source(path))):
            seen += 1
            assert target.startswith("/") and "apps/art98" not in target, f"{path.name}: {target}"
    assert seen >= 1
    for path in modules():
        if path.name != "api.mjs":
            assert "/apps/art98/api" not in strip_comments(source(path)), path.name


def test_every_class_name_in_a_module_starts_with_a98():
    for path in modules():
        text = strip_comments(source(path))
        for _quote, value in re.findall(r"className:\s*([`\"'])(.*?)\1", text):
            value = re.sub(r"\$\{[^}]*\}", " ", value)
            for token in value.split():
                assert token.startswith("a98"), f"{path.name}: {token}"
        for call in call_texts(text, "cx("):
            for _, value in re.findall(r"([\"'`])([^\"'`]*)\1", call):
                for token in value.split():
                    assert token.startswith("a98"), f"{path.name}: {token}"


def css() -> str:
    return source(UI / "art98.css")


def test_the_css_has_the_face_colour_and_the_font_stack_and_no_url_or_font_file():
    text = css()
    assert "--face: #c0c0c0" in text
    assert f"--font: {FONT_STACK}" in text
    assert "url(" not in text and "@font-face" not in text and "@import" not in text
    assert "11px/14px" in text


def test_the_css_has_the_title_bar_desktop_and_bevel_tokens():
    text = css()
    for token in ("#000080", "#1084d0", "#008080", "#ffffff", "#dfdfdf", "#808080", "#0a0a0a"):
        assert token in text
    assert "prefers-reduced-motion" in text and "image-rendering: pixelated" in text
    assert "outline: 1px dotted" in text


def test_every_css_class_starts_with_a98_and_nothing_uses_a_host_variable():
    text = strip_comments(css())
    selectors = text
    for _ in range(4):
        selectors = re.sub(r"\{[^{}]*\}", ";", selectors)
    classes = re.findall(r"\.([A-Za-z_][\w-]*)", selectors)
    assert classes and all(name.startswith("a98") for name in classes), [
        n for n in classes if not n.startswith("a98")
    ]
    used = set(re.findall(r"var\(\s*(--[\w-]+)", text))
    defined = set(re.findall(r"(--[\w-]+)\s*:", text))
    assert used <= defined, used - defined


def test_every_button_has_text_or_an_aria_label():
    checked = 0
    for path in modules():
        text = strip_comments(source(path))
        calls = [*call_texts(text, "h(Btn,"), *call_texts(text, 'h("button",')]
        for call in calls:
            if path.name == "win98.mjs" and "children" in call and "ariaLabel" in call:
                continue  # the Btn component itself passes its own children and label through
            checked += 1
            if "ariaLabel" in call or "aria-label" in call:
                continue
            rest = drop_props(call).replace("h(Btn,", "").replace('h("button",', "")
            assert re.search(r"[A-Za-z]", rest.strip(" ,()")), f"{path.name}: {call[:80]}"


def test_the_page_is_a_default_exported_function_that_imports_only_from_lib():
    text = strip_comments(source(UI / "index.mjs"))
    assert re.search(r"export default function \w+\(", text)
    assert "useNotify" in text and "usePolling" in text
    targets = IMPORT.findall(text)
    assert targets and all(t.startswith("./lib/") for t in targets)


def test_the_render_button_says_what_it_runs():
    assert "Render runs this script as Python on this PC" in source(UI / "lib" / "format.mjs")


def test_the_page_polls_only_through_the_visibility_aware_hook():
    for path in modules():
        text = strip_comments(source(path))
        if path.name != "live.mjs":
            assert "setInterval" not in text and "setTimeout" not in text, path.name
    live = strip_comments(source(UI / "lib" / "live.mjs"))
    assert "visibilityState" in live and "info.active" in live and "clearTimeout" in live


def test_the_page_makes_no_remote_request_of_its_own():
    for path in modules():
        text = strip_comments(source(path))
        if path.name != "links.mjs":  # the two link targets live in one file and are never fetched
            assert not re.search(r"https?://", text), path.name
        assert "XMLHttpRequest" not in text and "WebSocket" not in text, path.name


def test_the_panel_default_exports_a_function_and_imports_only_from_lib():
    text = strip_comments(source(UI / "panel.mjs"))
    assert re.search(r"export default function \w+\(", text)
    targets = IMPORT.findall(text)
    assert targets and all(t.startswith("./lib/") for t in targets)
    assert "LiveView" in text and "RevertButton" in text and "info.session" in text


def test_the_two_repository_links_come_from_one_file():
    text = strip_comments(source(UI / "lib" / "links.mjs"))
    assert "https://github.com/StanLukuvka/98artware-kirocrew" in text
    assert "https://github.com/StanLukuvka/98artware" in text
    assert text.count("https://") == 2
    assert "fetch" not in text


def test_every_container_rule_has_a_definite_width():
    # container-type: inline-size makes the inline size ignore the content. With auto side margins
    # Crew's column flexbox the element then shrinks to 0 px, so each such rule must set a width.
    css = re.sub(r"/\*.*?\*/", "", source(UI / "art98.css"), flags=re.S)
    rules = [m for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css) if "container-type" in m.group(2)]
    assert rules
    for m in rules:
        assert re.search(r"(?<![-\w])width:\s*100%", m.group(2)), m.group(1).strip()


CALL = re.compile(r"""\bapi\.(get|post|put|raw)\(\s*(["'`])((?:\\.|(?!\2).)*)\2""", re.S)


METHOD = {"get": "GET", "post": "POST", "put": "PUT", "raw": "GET"}


def ui_calls() -> list[tuple[str, str, str]]:
    """Return (file, method, path) for each `api.get/post/put/raw("...")` in the UI modules."""
    found = []
    for path in sorted(UI.rglob("*.mjs")):
        if "test" in path.relative_to(UI).parts:
            continue
        for match in CALL.finditer(path.read_text(encoding="utf-8")):
            raw = re.sub(r"\$\{[^}]*\}", "x", match.group(3)).partition("?")[0]
            found.append((path.name, METHOD[match.group(1)], raw))
    return found


def test_the_ui_makes_calls_the_check_can_see():
    assert len(ui_calls()) > 15


def test_every_address_the_ui_calls_is_in_the_route_table_under_api():
    backend = routes.Backend(load_config=Config)
    missing = []
    for file, method, path in ui_calls():
        if backend.router.find(method, "/api" + path) is None:
            missing.append(f"{file}: {method} {path}")
        if backend.router.find(method, path) is not None:
            missing.append(f"{file}: {method} {path} answers without /api")
    assert not missing, missing
