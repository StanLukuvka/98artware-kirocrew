"""Fake settings: finds art98.toml from the working folder up, like the real one."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """The fake client settings."""

    work: str = "work"
    token_file: str | None = None
    token: str | None = field(default=None, repr=False)
    root: Path = Path(".")

    @property
    def work_dir(self) -> Path:
        return (self.root / self.work).resolve()

    @property
    def token_path(self) -> Path:
        if self.token_file:
            return self.root / Path(self.token_file).expanduser()
        return self.work_dir / "vm.token"


def find(start: Path | None = None) -> Path | None:
    here = Path(start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / "art98.toml").is_file():
            return folder / "art98.toml"
    return None


def load(work: Path | str | None = None) -> Settings:
    path = find()
    values: dict = {}
    if path:
        data = tomllib.loads(path.read_text())
        values = dict(data.get("vm", {}))
    return Settings(**values, root=path.parent if path else Path.cwd())
