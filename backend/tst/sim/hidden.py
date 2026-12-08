"""Hidden true values (CLAUDE.md section 8; ADR-0007; sim-core SC-0008; M67r-B ruling 1).

A field that holds a value the player must never see is declared `field(metadata=HIDDEN)`
(or `field(default=..., metadata=HIDDEN)`). That is exactly what sim-core's `hidden_field()`
builds (`simcore.kernel.hidden.HIDDEN_KEY` in the field's metadata), so `hidden_names()` lists
it; it is spelled with `dataclasses.field` because mypy's dataclass plugin recognises only that
call, and would otherwise read every marked field as having a default.

The generic hidden-value harness (`tests/hidden/`) takes its arms from `hidden_names()`."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from simcore.kernel.hidden import HIDDEN_KEY, hidden_names

HIDDEN: Final = MappingProxyType({HIDDEN_KEY: True})

__all__ = ["HIDDEN", "hidden_names"]
