"""Pydantic models for Claude API structured output."""

from pydantic import BaseModel, Field


class RankedAsset(BaseModel):
    rank: int
    nct_id: str
    drug_name: str
    sponsor: str
    phase: str
    modality: str
    moa_similarity_score: float = Field(ge=0.0, le=1.0)
    patient_population_overlap: str  # "high" | "medium" | "low"
    competition_rationale: str


class QueryResult(BaseModel):
    ranked_assets: list[RankedAsset]
    total_candidates_considered: int
    landscape_summary: str
