"""Global search (M64; docs/ui/components.md): what the player can see, by name."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class GlobalSearchResultOut(BaseModel):
    kind: Literal["person", "product", "facility", "rival", "rival_product", "news"]
    id: int
    label: str
    detail: str = Field(description="A role, a category, a place, 'Rival' or a news item's date")
    path: str = Field(description="The route under /game/<save>/")


class GlobalSearchOut(BaseModel):
    query: str
    total: int = Field(description="Matches before the limit")
    results: list[GlobalSearchResultOut] = Field(
        description="Best first: names starting with the query, then people, products, "
        "facilities, rivals and news"
    )
