"""Typed errors with clear, user-facing messages.

The CLI converts these into a single readable line (no tracebacks) -- see ROADMAP
acceptance criteria ("Clear errors for bad/renamed columns and invalid attribute names").
"""

from __future__ import annotations


class NextModError(Exception):
    """Base class for all expected, user-facing errors in The Next... ."""


class ConfigError(NextModError):
    """A config file is missing, malformed, or internally inconsistent."""


class AttributeNameError(NextModError):
    """An attribute name is not in the canonical namespace."""


class ValidationError(NextModError):
    """A dataset (legends or players) violates a data contract."""


class ColumnMappingError(NextModError):
    """A Player Export column could not be mapped, or an expected column is missing."""
