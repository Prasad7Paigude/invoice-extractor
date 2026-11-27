"""Source-grounding contracts for semantically extracted invoice fields.

Grounding is stored separately from the semantic extraction so the original
Gemini output is never altered. A field with no reliable evidence keeps its
semantic value and receives no coordinates.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

GroundingStatus = Literal["matched", "unmatched", "ambiguous", "not_found"]


class FieldGrounding(BaseModel):
    value: str | None = None
    page: int | None = Field(default=None, ge=1)
    bbox: list[float] | None = Field(default=None, min_length=4, max_length=4)
    status: GroundingStatus = "not_found"
    method: str | None = None
    matched_text: str | None = None
    candidates: int = Field(default=0, ge=0)


class GroundingSummary(BaseModel):
    matched: int = 0
    unmatched: int = 0
    ambiguous: int = 0
    not_found: int = 0
    total: int = 0


class GroundingReport(BaseModel):
    """Field-level grounding indexed by canonical field path.

    Line-item fields use ``line_items.<sr_no-or-index>.<field>`` keys.
    """

    fields: dict[str, FieldGrounding] = Field(default_factory=dict)
    summary: GroundingSummary = Field(default_factory=GroundingSummary)
    algorithm_version: str = "grounding-v1"
