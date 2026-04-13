"""
Shared data models for the Genomic Variant Analysis Pipeline.
"""
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime
import json


@dataclass
class Variant:
    """Raw variant data from NCBI ClinVar."""
    variation_id: str
    variation_name: Optional[str] = None
    variation_type: Optional[str] = None
    clinical_significance: Optional[str] = None
    gene_symbol: Optional[str] = None
    review_status: Optional[str] = None
    conditions: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "variation_id": self.variation_id,
            "variation_name": self.variation_name,
            "variation_type": self.variation_type,
            "clinical_significance": self.clinical_significance,
            "gene_symbol": self.gene_symbol,
            "review_status": self.review_status,
            "conditions": self.conditions
        }
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict())
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Variant":
        return cls(
            variation_id=data.get("variation_id", ""),
            variation_name=data.get("variation_name"),
            variation_type=data.get("variation_type"),
            clinical_significance=data.get("clinical_significance"),
            gene_symbol=data.get("gene_symbol"),
            review_status=data.get("review_status"),
            conditions=data.get("conditions", [])
        )


@dataclass
class GeneAnnotation:
    """Gene annotation information."""
    symbol: str
    chromosome: Optional[str] = None
    is_oncogene: bool = False
    annotation_source: str = "unknown"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "chromosome": self.chromosome,
            "is_oncogene": self.is_oncogene,
            "annotation_source": self.annotation_source
        }


@dataclass
class ProcessedVariant:
    """Enriched variant data after processing."""
    original: Dict[str, Any]
    risk_score: float
    pathogenicity_class: str
    hash_id: str
    gene_annotations: Dict[str, Any]
    processed: bool = True
    processed_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "original": self.original,
            "risk_score": self.risk_score,
            "pathogenicity_class": self.pathogenicity_class,
            "hash_id": self.hash_id,
            "gene_annotations": self.gene_annotations,
            "processed": self.processed,
            "processed_at": self.processed_at
        }
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict())
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProcessedVariant":
        return cls(
            original=data.get("original", {}),
            risk_score=data.get("risk_score", 0.0),
            pathogenicity_class=data.get("pathogenicity_class", "UNKNOWN"),
            hash_id=data.get("hash_id", ""),
            gene_annotations=data.get("gene_annotations", {}),
            processed=data.get("processed", True),
            processed_at=data.get("processed_at", datetime.utcnow().isoformat())
        )


@dataclass
class AnalysisResult:
    """Results from R statistical analysis."""
    count: int
    mean_risk: float
    median_risk: float
    sd_risk: float
    high_risk_count: int
    high_risk_percentage: float
    pathogenicity_distribution: Dict[str, int] = field(default_factory=dict)
    top_genes: Dict[str, int] = field(default_factory=dict)
    analysis_timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "count": self.count,
            "mean_risk": self.mean_risk,
            "median_risk": self.median_risk,
            "sd_risk": self.sd_risk,
            "high_risk_count": self.high_risk_count,
            "high_risk_percentage": self.high_risk_percentage,
            "pathogenicity_distribution": self.pathogenicity_distribution,
            "top_genes": self.top_genes,
            "analysis_timestamp": self.analysis_timestamp
        }
