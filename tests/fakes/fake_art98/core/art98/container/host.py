"""A fake host module: the error the real container layer raises when the engine fails."""

from __future__ import annotations

from ..errors import Art98Error


class ContainerError(Art98Error, RuntimeError):
    """The container engine failed or is not available."""
