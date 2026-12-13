#!/usr/bin/env python3
"""Thin local delegator to the single-source core/runtime/memory_bridge.py."""
from pathlib import Path
import sys

_CORE = Path(__file__).resolve().parents[2] / "core/runtime/memory_bridge.py"
_CODE = compile(_CORE.read_bytes(), str(_CORE), "exec")
exec(_CODE, globals())
