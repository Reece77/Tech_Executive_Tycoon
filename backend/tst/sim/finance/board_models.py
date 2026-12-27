"""The board's year, requests and answers (docs/formulas.md 71, M77): GameState's `board_room`
sub-state. The seats themselves stay in `finance.models.BoardSeat` (14.6).

`BoardYear.leniency` and `BoardRequest.firmness` are HIDDEN: the API shows the published lines
and a request's words, never how much room the directors truly have."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from tst.sim.hidden import HIDDEN


@dataclass(frozen=True, slots=True)
class BoardYear:
    """What the board of one company expects of one calendar year (71.1)."""

    company_id: int
    year: int
    set_turn: int
    money_kind: str  # "margin" (a profitable company) or "runway" (one that burns cash)
    money_target: float  # operating margin (ratio), or months of runway
    milestone: str  # "launch", "region" or "ipo_ready"
    leniency: float = field(metadata=HIDDEN)  # points under a published line it still approves
    growth_target: float | None = None  # annual MRR growth (ratio); None: too young to say
    growth_now: float | None = None  # g6 at the last month end the board looked
    money_now: float | None = None  # the margin or the runway then; None: no runway limit
    milestone_turn: int | None = None  # the month the milestone was reached
    warned: tuple[str, ...] = ()  # the decision lines it has warned about (71.2)
    verdict: int | None = None  # expectations met at the year's end


@dataclass(frozen=True, slots=True)
class BoardRequest:
    """Something the board asks of the CEO (71.3): one open at a time."""

    company_id: int
    made_turn: int
    kind: str  # one of board_config.REQUEST_KINDS
    firmness: float = field(metadata=HIDDEN)  # how good an answer it takes to move them
    share: float = 0.0  # cut_burn: the share of the burn to cut
    baseline_cents: int = 0  # cut_burn: the monthly net burn when asked
    months: int = 0  # months to do it in (delay_region: to wait)
    status: str = "open"  # open, accepted, dropped, refused, lapsed, kept, missed
    negotiated: str = ""  # the meeting move tried ("" none)
    answered_turn: int | None = None
    deadline_turn: int | None = None  # once accepted


@dataclass(frozen=True, slots=True)
class BoardAsk:
    """Something the CEO asked of the board, and its answer (71.3)."""

    company_id: int
    turn: int
    kind: str  # one of board_config.ASK_KINDS
    granted: bool
    until_turn: int  # a grant runs to this month; a refusal closes the question to it
    reason: str = ""  # PUBLIC: what the board said


@dataclass(frozen=True, slots=True)
class BoardState:
    """Every collection in the order it was made (years by company, then year)."""

    years: tuple[BoardYear, ...] = ()
    requests: tuple[BoardRequest, ...] = ()
    asks: tuple[BoardAsk, ...] = ()

    def year(self, company_id: int, year: int) -> BoardYear | None:
        return next((y for y in self.years if y.company_id == company_id and y.year == year), None)

    def latest(self, company_id: int) -> BoardYear | None:
        """The year in force: the last one set."""
        return next((y for y in reversed(self.years) if y.company_id == company_id), None)

    def requests_of(self, company_id: int) -> tuple[BoardRequest, ...]:
        return tuple(r for r in self.requests if r.company_id == company_id)

    def open_request(self, company_id: int) -> BoardRequest | None:
        return next((r for r in self.requests_of(company_id) if r.status == "open"), None)

    def asks_of(self, company_id: int) -> tuple[BoardAsk, ...]:
        return tuple(a for a in self.asks if a.company_id == company_id)

    def granted(self, company_id: int, kind: str, turn: int) -> BoardAsk | None:
        """The board's standing yes to `kind`, while it runs."""
        return next(
            (
                a
                for a in reversed(self.asks_of(company_id))
                if a.kind == kind and a.granted and a.turn <= turn <= a.until_turn
            ),
            None,
        )

    def with_year(self, item: BoardYear) -> BoardState:
        kept = [y for y in self.years if (y.company_id, y.year) != (item.company_id, item.year)]
        return replace(self, years=tuple(sorted([*kept, item], key=_year_key)))

    def with_request(self, item: BoardRequest) -> BoardState:
        """`item` replaces the request the same board made in the same month, or joins the end."""
        key = (item.company_id, item.made_turn)
        if any((r.company_id, r.made_turn) == key for r in self.requests):
            return replace(
                self,
                requests=tuple(
                    item if (r.company_id, r.made_turn) == key else r for r in self.requests
                ),
            )
        return replace(self, requests=(*self.requests, item))

    def moved(self, old: int, new: int) -> BoardState:
        """The board of `old` now sits at `new` (a holding company formed, 31.2)."""
        return BoardState(
            years=tuple(
                sorted(
                    (replace(y, company_id=new) if y.company_id == old else y for y in self.years),
                    key=_year_key,
                )
            ),
            requests=tuple(
                replace(r, company_id=new) if r.company_id == old else r for r in self.requests
            ),
            asks=tuple(replace(a, company_id=new) if a.company_id == old else a for a in self.asks),
        )

    def with_ask(self, item: BoardAsk) -> BoardState:
        return replace(self, asks=(*self.asks, item))


def _year_key(y: BoardYear) -> tuple[int, int]:
    return y.company_id, y.year
