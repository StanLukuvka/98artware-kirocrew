"""Fake error classes with the names and bases of the real ones."""

from __future__ import annotations


class Art98Error(Exception):
    """The base of every fake art98 error."""


class UsageError(Art98Error, ValueError):
    """A mistake in what the caller passed."""
