"""
Configuration settings for the Genomic Variant Analysis Pipeline.
"""
import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Config:
    """Pipeline configuration with sensible defaults."""
    
    # ===========================================
    # NCBI Settings
    # ===========================================
    # Your email (required by NCBI E-utilities)
    NCBI_EMAIL: str = field(
        default_factory=lambda: os.getenv("NCBI_EMAIL", "your_email@example.com")
    )
    # Optional API key - increases rate limit from 3 to 10 requests/second
    NCBI_API_KEY: Optional[str] = field(
        default_factory=lambda: os.getenv("NCBI_API_KEY", "")
    )
    
    # ===========================================
    # RabbitMQ Settings
    # ===========================================
    RABBITMQ_HOST: str = field(
        default_factory=lambda: os.getenv("RABBITMQ_HOST", "localhost")
    )
    RABBITMQ_PORT: int = field(
        default_factory=lambda: int(os.getenv("RABBITMQ_PORT", "5672"))
    )
    RABBITMQ_USER: str = field(
        default_factory=lambda: os.getenv("RABBITMQ_USER", "genomic")
    )
    RABBITMQ_PASS: str = field(
        default_factory=lambda: os.getenv("RABBITMQ_PASS", "pipeline123")
    )
    
    # ===========================================
    # Queue Names
    # ===========================================
    QUEUE_RAW_VARIANTS: str = "raw_variants"
    QUEUE_PROCESSED: str = "processed_variants"
    QUEUE_FOR_R: str = "variants_for_r_analysis"
    
    # ===========================================
    # Processing Settings
    # ===========================================
    # Number of parallel workers for CPU-bound tasks
    NUM_WORKERS: int = field(
        default_factory=lambda: int(os.getenv("NUM_WORKERS", "4"))
    )
    # Batch size for processing
    BATCH_SIZE: int = field(
        default_factory=lambda: int(os.getenv("BATCH_SIZE", "20"))
    )
    
    # ===========================================
    # R Analysis Settings
    # ===========================================
    R_ANALYSIS_BATCH_SIZE: int = 20
    R_SCRIPT_PATH: str = "r_scripts/variant_analysis.R"
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        if self.NCBI_EMAIL == "your_email@example.com":
            print("⚠️  Warning: Using default NCBI email. Set NCBI_EMAIL env var.")
        
        if self.NUM_WORKERS < 1:
            self.NUM_WORKERS = 1
        
        if self.BATCH_SIZE < 1:
            self.BATCH_SIZE = 1


# Singleton instance
_config_instance: Optional[Config] = None


def get_config() -> Config:
    """Get or create the configuration singleton."""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance
