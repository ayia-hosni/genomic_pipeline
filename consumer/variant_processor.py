"""
Parallel Variant Processor

Consumes variants from RabbitMQ and processes them in parallel using
Python's multiprocessing capabilities.

Demonstrates:
- Message queue consumption patterns
- Parallel processing with ProcessPoolExecutor
- CPU-bound task distribution
- Batch processing for efficiency

Usage:
    python -m consumer.variant_processor
"""
import json
import sys
import hashlib
import signal
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import cpu_count
from typing import Dict, Any, List, Optional
from datetime import datetime

try:
    import pika
except ImportError:
    print("Please install pika: pip install pika")
    sys.exit(1)

# Add parent directory to path for imports
sys.path.insert(0, str(__file__).rsplit("/", 2)[0])
from config.settings import Config, get_config


# ===========================================================================
# Processing Functions (run in separate processes)
# ===========================================================================

def calculate_risk_score(variant: Dict[str, Any]) -> float:
    """
    Calculate a risk score based on clinical significance.
    
    In a production system, this would use:
    - Machine learning models
    - Population frequency databases (gnomAD, ExAC)
    - Functional prediction algorithms (SIFT, PolyPhen)
    - Literature evidence scores
    
    Args:
        variant: Variant data dictionary
        
    Returns:
        Risk score between 0.0 and 1.0
    """
    significance = (variant.get("clinical_significance") or "").lower()
    
    # Risk mapping based on ACMG/AMP guidelines
    score_map = {
        "pathogenic": 0.95,
        "likely pathogenic": 0.80,
        "pathogenic/likely pathogenic": 0.87,
        "uncertain significance": 0.50,
        "conflicting": 0.50,
        "likely benign": 0.20,
        "benign": 0.05,
        "benign/likely benign": 0.10,
    }
    
    # Check for matches
    for key, score in score_map.items():
        if key in significance:
            return score
    
    # Default for unknown significance
    return 0.50


def classify_pathogenicity(risk_score: float) -> str:
    """
    Classify variant based on risk score.
    
    Args:
        risk_score: Score between 0.0 and 1.0
        
    Returns:
        Classification string
    """
    if risk_score >= 0.85:
        return "HIGH_RISK"
    elif risk_score >= 0.65:
        return "MODERATE_HIGH_RISK"
    elif risk_score >= 0.40:
        return "MODERATE_RISK"
    elif risk_score >= 0.15:
        return "LOW_RISK"
    return "BENIGN"


def annotate_gene(gene_symbol: str) -> Dict[str, Any]:
    """
    Annotate gene with additional information.
    
    In production, this would query:
    - HGNC (Hugo Gene Nomenclature Committee)
    - UniProt for protein information
    - OMIM for disease associations
    - ClinGen for gene-disease validity
    
    Args:
        gene_symbol: Official gene symbol
        
    Returns:
        Gene annotation dictionary
    """
    if not gene_symbol:
        return {
            "symbol": "UNKNOWN",
            "chromosome": None,
            "is_oncogene": False,
            "is_tumor_suppressor": False,
            "annotation_source": "none"
        }
    
    # Well-known cancer genes (simplified mock database)
    cancer_genes = {
        "BRCA1": {"chr": "17", "oncogene": False, "tumor_suppressor": True},
        "BRCA2": {"chr": "13", "oncogene": False, "tumor_suppressor": True},
        "TP53": {"chr": "17", "oncogene": False, "tumor_suppressor": True},
        "PTEN": {"chr": "10", "oncogene": False, "tumor_suppressor": True},
        "APC": {"chr": "5", "oncogene": False, "tumor_suppressor": True},
        "KRAS": {"chr": "12", "oncogene": True, "tumor_suppressor": False},
        "EGFR": {"chr": "7", "oncogene": True, "tumor_suppressor": False},
        "MYC": {"chr": "8", "oncogene": True, "tumor_suppressor": False},
        "ERBB2": {"chr": "17", "oncogene": True, "tumor_suppressor": False},
        "PIK3CA": {"chr": "3", "oncogene": True, "tumor_suppressor": False},
    }
    
    symbol_upper = gene_symbol.upper()
    gene_info = cancer_genes.get(symbol_upper, {})
    
    return {
        "symbol": gene_symbol,
        "chromosome": gene_info.get("chr"),
        "is_oncogene": gene_info.get("oncogene", False),
        "is_tumor_suppressor": gene_info.get("tumor_suppressor", False),
        "annotation_source": "mock_database" if gene_info else "unknown"
    }


def process_single_variant(variant: Dict[str, Any]) -> Dict[str, Any]:
    """
    Process a single variant - CPU-bound task.
    
    This function runs in a separate process for true parallelism.
    
    Args:
        variant: Raw variant data
        
    Returns:
        Enriched variant with risk score, classification, and annotations
    """
    # Calculate risk score
    risk_score = calculate_risk_score(variant)
    
    # Classify pathogenicity
    pathogenicity = classify_pathogenicity(risk_score)
    
    # Generate unique hash ID for tracking
    variant_str = json.dumps(variant, sort_keys=True)
    hash_id = hashlib.sha256(variant_str.encode()).hexdigest()[:16]
    
    # Annotate gene
    gene = variant.get("gene_symbol") or "UNKNOWN"
    gene_annotations = annotate_gene(gene)
    
    # Return enriched variant
    return {
        "original": variant,
        "risk_score": risk_score,
        "pathogenicity_class": pathogenicity,
        "hash_id": hash_id,
        "gene_annotations": gene_annotations,
        "processed": True,
        "processed_at": datetime.utcnow().isoformat()
    }


# ===========================================================================
# Main Processor Class
# ===========================================================================

class ParallelVariantProcessor:
    """
    Consumes variants from RabbitMQ and processes them in parallel.
    
    Features:
    - Batch processing for efficiency
    - ProcessPoolExecutor for CPU-bound parallelism
    - Message acknowledgment for reliability
    - Graceful shutdown handling
    """
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self.connection: Optional[pika.BlockingConnection] = None
        self.channel = None
        self.batch: List[Dict[str, Any]] = []
        self.processed_count = 0
        self.running = True
        
        # Handle graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully."""
        print("\n⚠️  Shutdown signal received...")
        self.running = False
        if self.channel:
            self.channel.stop_consuming()
    
    def connect(self) -> None:
        """Connect to RabbitMQ broker."""
        credentials = pika.PlainCredentials(
            self.config.RABBITMQ_USER,
            self.config.RABBITMQ_PASS
        )
        parameters = pika.ConnectionParameters(
            host=self.config.RABBITMQ_HOST,
            port=self.config.RABBITMQ_PORT,
            credentials=credentials,
            heartbeat=600,
            blocked_connection_timeout=300
        )
        
        try:
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            
            # Declare queues
            self.channel.queue_declare(
                queue=self.config.QUEUE_RAW_VARIANTS,
                durable=True
            )
            self.channel.queue_declare(
                queue=self.config.QUEUE_FOR_R,
                durable=True
            )
            
            # Fair dispatch - process one message at a time per worker
            self.channel.basic_qos(prefetch_count=self.config.BATCH_SIZE)
            
            num_workers = min(self.config.NUM_WORKERS, cpu_count())
            print(f"✓ Connected to RabbitMQ")
            print(f"  Using {num_workers} parallel workers")
            print(f"  Batch size: {self.config.BATCH_SIZE}")
            
        except pika.exceptions.AMQPConnectionError as e:
            print(f"✗ Failed to connect to RabbitMQ: {e}")
            raise
    
    def process_batch_parallel(self, variants: List[Dict]) -> List[Dict]:
        """
        Process a batch of variants in parallel using multiple processes.
        
        Args:
            variants: List of raw variants to process
            
        Returns:
            List of processed/enriched variants
        """
        num_workers = min(self.config.NUM_WORKERS, cpu_count(), len(variants))
        
        if num_workers <= 0:
            return []
        
        results = []
        
        with ProcessPoolExecutor(max_workers=num_workers) as executor:
            # Submit all variants for processing
            future_to_variant = {
                executor.submit(process_single_variant, v): v 
                for v in variants
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_variant):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    variant = future_to_variant[future]
                    print(f"  ⚠ Error processing variant {variant.get('variation_id')}: {e}")
        
        return results
    
    def publish_to_r_queue(self, processed_variants: List[Dict]) -> int:
        """
        Send processed variants to R analysis queue.
        
        Args:
            processed_variants: List of processed variants
            
        Returns:
            Number of variants published
        """
        count = 0
        for variant in processed_variants:
            try:
                self.channel.basic_publish(
                    exchange='',
                    routing_key=self.config.QUEUE_FOR_R,
                    body=json.dumps(variant),
                    properties=pika.BasicProperties(
                        delivery_mode=2,  # Persistent
                        content_type='application/json'
                    )
                )
                count += 1
            except Exception as e:
                print(f"  ⚠ Failed to publish to R queue: {e}")
        
        return count
    
    def callback(self, ch, method, properties, body) -> None:
        """
        Handle incoming variant message.
        
        Accumulates variants into batches for efficient parallel processing.
        """
        try:
            variant = json.loads(body)
            self.batch.append(variant)
            
            # Process when batch is full
            if len(self.batch) >= self.config.BATCH_SIZE:
                self._process_current_batch()
            
            # Acknowledge message
            ch.basic_ack(delivery_tag=method.delivery_tag)
            
        except json.JSONDecodeError as e:
            print(f"  ⚠ Invalid JSON message: {e}")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
    
    def _process_current_batch(self) -> None:
        """Process the current batch of variants."""
        if not self.batch:
            return
        
        batch_num = self.processed_count // self.config.BATCH_SIZE + 1
        print(f"\n⚙️  Processing batch #{batch_num} ({len(self.batch)} variants)...")
        
        start_time = datetime.now()
        
        # Parallel processing
        processed = self.process_batch_parallel(self.batch)
        
        # Calculate statistics
        processing_time = (datetime.now() - start_time).total_seconds()
        high_risk = sum(1 for v in processed if v.get("pathogenicity_class") == "HIGH_RISK")
        avg_risk = sum(v.get("risk_score", 0) for v in processed) / len(processed) if processed else 0
        
        # Forward to R analysis queue
        published = self.publish_to_r_queue(processed)
        
        self.processed_count += len(processed)
        
        print(f"   ✓ Processed: {len(processed)} variants in {processing_time:.2f}s")
        print(f"   ✓ High risk: {high_risk} | Avg risk: {avg_risk:.3f}")
        print(f"   ✓ Forwarded to R queue: {published}")
        print(f"   📊 Total processed: {self.processed_count}")
        
        # Clear batch
        self.batch = []
    
    def run(self) -> None:
        """Start consuming and processing messages."""
        print(f"\n{'='*60}")
        print(f"⚙️  Parallel Variant Processor")
        print(f"{'='*60}")
        
        self.connect()
        
        self.channel.basic_consume(
            queue=self.config.QUEUE_RAW_VARIANTS,
            on_message_callback=self.callback
        )
        
        print(f"\n🎧 Listening on queue: {self.config.QUEUE_RAW_VARIANTS}")
        print(f"   Press CTRL+C to exit\n")
        
        try:
            self.channel.start_consuming()
            
        except KeyboardInterrupt:
            pass
        
        finally:
            # Process any remaining batch
            if self.batch:
                print(f"\n⚙️  Processing final batch ({len(self.batch)} variants)...")
                self._process_current_batch()
            
            print(f"\n{'='*60}")
            print(f"✓ Processor shutdown complete")
            print(f"  Total variants processed: {self.processed_count}")
            print(f"{'='*60}")
            
            if self.connection and self.connection.is_open:
                self.connection.close()


def main():
    """CLI entry point."""
    processor = ParallelVariantProcessor()
    processor.run()


if __name__ == "__main__":
    main()
