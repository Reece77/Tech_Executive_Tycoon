"""Global search (M64; docs/ui/components.md): one read-only route over what the player can see
by name: their people, their group's products, facilities and mines, rivals, and the living
world's news. It reuses the command palette's index (M29, 42.4), which shows only public names
and the player's own records, and adds news; no hidden value (potential, hidden traits, true
grades) is read or returned (CLAUDE.md 8; the paired-state test holds it byte-identical)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from tst.api.deps import DataDep, SettingsDep
from tst.api.labels import news_text
from tst.api.routers.game import _path
from tst.api.routers.onboarding import palette
from tst.api.routers.saves import ERRORS
from tst.api.schemas.search import GlobalSearchOut, GlobalSearchResultOut
from tst.api.world_views import KIND_LABELS
from tst.db import repository
from tst.loader import LoadedData
from tst.sim.calendar import format_turn
from tst.sim.state import GameState

router = APIRouter(prefix="/api/saves/{save_id}", tags=["search"])

SEARCH_LIMIT = 20  # results a page by default (a display count, not a game value)
SEARCH_LIMIT_MAX = 50
KIND_ORDER = {"person": 0, "product": 1, "facility": 2, "rival": 3, "rival_product": 4, "news": 5}


def index(state: GameState, data: LoadedData) -> list[GlobalSearchResultOut]:
    """Everything search can find, in a fixed order: the palette's entries, then news."""
    out = [
        GlobalSearchResultOut(kind=e.kind, id=e.id, label=e.label, detail=e.detail, path=e.path)
        for e in palette(state, data)
    ]
    for n in reversed(state.world_news):
        where = "competitors/news"
        if n.company_id is not None:
            where += f"?company={n.company_id}"
        out.append(
            GlobalSearchResultOut(
                kind="news",
                id=n.id,
                label=news_text(n.message),  # M71 (review 12 A53): as the feed shows it
                detail=f"{format_turn(n.turn)} · {KIND_LABELS.get(n.kind, n.kind)}",
                path=where,
            )
        )
    return out


def search(entries: list[GlobalSearchResultOut], query: str) -> list[GlobalSearchResultOut]:
    """Entries whose label or detail contains every word of the query; names that start with
    the first word first, then by kind, then by label (stable for equal keys)."""
    words = query.lower().split()
    if not words:
        return []
    hits = [e for e in entries if all(w in f"{e.label} {e.detail}".lower() for w in words)]
    return sorted(
        hits,
        key=lambda e: (
            0 if e.label.lower().startswith(words[0]) else 1,
            KIND_ORDER[e.kind],
            e.label.lower(),
            e.id,
        ),
    )


@router.get("/search", response_model=GlobalSearchOut, responses=ERRORS, operation_id="search")
def get_search(
    save_id: str,
    settings: SettingsDep,
    data: DataDep,
    q: Annotated[str, Query(min_length=1, max_length=80)],
    limit: Annotated[int, Query(ge=1, le=SEARCH_LIMIT_MAX)] = SEARCH_LIMIT,
) -> GlobalSearchOut:
    """People, products, facilities, rivals and news matching every word of `q`."""
    with repository.read_session(_path(settings, save_id)) as session:
        state = repository.read_state(session)
    hits = search(index(state, data), q)
    return GlobalSearchOut(query=q, total=len(hits), results=hits[:limit])
