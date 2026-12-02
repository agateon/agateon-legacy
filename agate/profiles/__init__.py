"""Agateon v0.9.0 Profile Loader, Builtin Profiles, and Multi-Profile Composer."""

from __future__ import annotations

from agate.profiles.composer import (
    ProfileCompositionConflictError,
    compose_profiles,
    resolve_and_compose_profiles,
)
from agate.profiles.loader import (
    BUILTIN_PROFILES_DIR,
    ProfileLoadError,
    load_builtin_profile,
    load_profile_from_file,
    load_profile_from_yaml_text,
)

__all__ = [
    "BUILTIN_PROFILES_DIR",
    "ProfileCompositionConflictError",
    "ProfileLoadError",
    "compose_profiles",
    "load_builtin_profile",
    "load_profile_from_file",
    "load_profile_from_yaml_text",
    "resolve_and_compose_profiles",
]
