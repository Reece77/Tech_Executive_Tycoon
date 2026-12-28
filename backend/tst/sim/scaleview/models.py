"""Frozen M78 records (docs/formulas.md 72). GameState holds one `ScaleState`: the player's MVNO
agreements and the runway warnings given to a parent beside a profitable unit. Persisted in
`scale_record` (migration 0078_m78), one row a record. Nothing here is hidden."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Mvno:
    """A company's agreement to sell on a network owner's capacity in a region (72.3)."""

    company_id: int
    region: str
    host_id: int  # the network owner's company
    turn: int


@dataclass(frozen=True, slots=True)
class RunwayWarning:
    """A runway threshold a company was warned at (72.5): one row while its cash is short, removed
    once its runway is back above the longest threshold."""

    company_id: int
    months: int  # the threshold
    turn: int


@dataclass(frozen=True, slots=True)
class ScaleState:
    mvnos: tuple[Mvno, ...] = ()
    warnings: tuple[RunwayWarning, ...] = ()

    def mvno(self, company_id: int, region: str) -> Mvno | None:
        return next(
            (m for m in self.mvnos if m.company_id == company_id and m.region == region), None
        )

    def warned(self, company_id: int) -> tuple[RunwayWarning, ...]:
        return tuple(w for w in self.warnings if w.company_id == company_id)
