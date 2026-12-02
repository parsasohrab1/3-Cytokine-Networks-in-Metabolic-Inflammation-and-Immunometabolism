from typing import Literal

from pydantic import BaseModel, Field


Tissue = Literal["adipose", "liver", "pancreas"]
Species = Literal["human", "mouse"]
Layer = Literal["transcriptome", "proteome", "metabolome"]
Relation = Literal["induces", "inhibits"]


class NodeIn(BaseModel):
    symbol: str
    x: float = 0
    y: float = 0


class EdgeIn(BaseModel):
    source: str
    target: str
    relation: Relation


class HypothesisBody(BaseModel):
    title: str = ""
    tissue: Tissue
    species: Species
    contrast: str = ""
    hypothesis: str = ""
    analysis_plan: str = ""
    primary_endpoint: str = ""
    declared_layers: list[Layer] = Field(default_factory=list)
    nodes: list[NodeIn]
    edges: list[EdgeIn]


class HypothesisCreate(HypothesisBody):
    investigator_alias: str
    institution: str = ""
    email: str | None = None
    consent: bool


class EraseIn(BaseModel):
    confirm: str
