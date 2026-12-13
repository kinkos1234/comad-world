#!/usr/bin/env python3
"""Thin local delegator to the single-source core/runtime/boundary_guard.py."""
from pathlib import Path

_CORE = Path(__file__).resolve().parents[2] / "core/runtime/boundary_guard.py"
_CODE = compile(_CORE.read_bytes(), str(_CORE), "exec")
exec(_CODE, globals())
