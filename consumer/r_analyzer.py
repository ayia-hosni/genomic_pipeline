"""
R Statistical Analyzer

Consumes processed variants and performs statistical analysis using R.

Demonstrates:
- Python-R integration via rpy2
- Statistical analysis pipelines
- Queue consumption patterns
- Batch analytics

Note: This module requires R and rpy2 to be installed.
If R is not available, it falls back to Python-based analysis.

Usage:
    python -m consumer.r_analyzer
"""
import json
import sys
import signal
from typing import Dict, Any, List, Optional
from datetime import datetime
import statistics

try:
    import pika
except ImportError:
    print("Please install pika: pip install pika")
    sys.exit(1)

# Add parent directory to path
sys.path.insert(0, str(__file__).rsplit("/", 2)[0])
from config.settings import Config, get_config

# Try to import rpy2 for R integration
R_AVAILABLE = False
try:
    import rpy2.robjects as robjects
    from rpy2.robjects import pandas2ri
    R_AVAILABLE = True
    print("✓ R integration available via rpy2")
except ImportError:
    print("⚠️  rpy2 not installed - using Python fallback for analysis")


class PythonAnalyzer:
    """
    Python-based fallback analyzer when R is not available.
    
    Provides equivalent statistical analysis using pure Python.
    """
    
    def analyze_variants(self, variants: List[Dict]) -> Dict[str, Any]:
        """Perform statistical analysis on processed variants."""
        if not variants:
            return {"error": "No variants to analyze"}
        
        # Extract risk scores
        risk_scores = [
            v.get("risk_score", 0.5) 
            for v in variants
        ]
        
        # Calculate statistics
        stats = {
            "count": len(risk_scores),
            "mean_risk": statistics.mean(risk_scores),
            "median_risk": statistics.median(risk_scores),
            "sd_risk": statistics.stdev(risk_scores) if len(risk_scores) > 1 else 0,
            "min_risk": min(risk_scores),
            "max_risk": max(risk_scores),
            "high_risk_count": sum(1 for r in risk_scores if r >= 0.8),
            "high_risk_percentage": (sum(1 for r in risk_scores if r >= 0.8) / len(risk_scores)) * 100
        }
        
        # Pathogenicity distribution
        path_classes = [v.get("pathogenicity_class", "UNKNOWN") for v in variants]
        path_dist = {}
        for pc in path_classes:
            path_dist[pc] = path_dist.get(pc, 0) + 1
        
        # Gene frequency
        genes = [
            v.get("gene_annotations", {}).get("symbol", "UNKNOWN") 
            for v in variants
        ]
        gene_freq = {}
        for gene in genes:
            gene_freq[gene] = gene_freq.get(gene, 0) + 1
        
        # Sort and get top 10 genes
        top_genes = dict(
            sorted(gene_freq.items(), key=lambda x: x[1], reverse=True)[:10]
        )
        
        # Risk quartiles
        sorted_scores = sorted(risk_scores)
        n = len(sorted_scores)
        quartiles = {
            "Q1": sorted_scores[n // 4] if n >= 4 else sorted_scores[0],
            "Q2": sorted_scores[n // 2] if n >= 2 else sorted_scores[0],
            "Q3": sorted_scores[3 * n // 4] if n >= 4 else sorted_scores[-1]
        }
        
        return {
            "summary_statistics": stats,
            "pathogenicity_distribution": path_dist,
            "top_genes": top_genes,
            "risk_quartiles": quartiles,
            "analysis_method": "python"
        }
    
    def test_association(self, variants: List[Dict]) -> Dict[str, Any]:
        """
        Test gene-pathogenicity association.
        
        Note: Full chi-square test requires scipy.
        This provides a simplified analysis.
        """
        if len(variants) < 10:
            return {
                "error": "Insufficient data for association test",
                "count": len(variants)
            }
        
        # Build contingency counts
        gene_path_counts = {}
        for v in variants:
            gene = v.get("gene_annotations", {}).get("symbol", "UNKNOWN")
            path = v.get("pathogenicity_class", "UNKNOWN")
            key = (gene, path)
            gene_path_counts[key] = gene_path_counts.get(key, 0) + 1
        
        unique_genes = len(set(k[0] for k in gene_path_counts.keys()))
        unique_paths = len(set(k[1] for k in gene_path_counts.keys()))
        
        return {
            "test": "Association Summary (chi-square requires scipy)",
            "unique_genes": unique_genes,
            "unique_pathogenicity_classes": unique_paths,
            "total_combinations": len(gene_path_counts),
            "analysis_method": "python"
        }


class RAnalyzer:
    """
    R-based statistical analyzer using rpy2.
    
    Provides advanced statistical analysis using R's capabilities.
    """
    
    def __init__(self):
        if not R_AVAILABLE:
            raise RuntimeError("R/rpy2 not available")
        
        # Initialize R
        self._init_r_functions()
    
    def _init_r_functions(self):
        """Load R analysis functions."""
        robjects.r('''
            library(jsonlite)
            
            analyze_variants <- function(variants_json) {
                variants <- fromJSON(variants_json)
                
                # Extract risk scores
                risk_scores <- sapply(variants, function(v) {
                    if (!is.null(v$risk_score)) v$risk_score else 0.5
                })
                
                # Statistical summary
                stats <- list(
                    count = length(risk_scores),
                    mean_risk = mean(risk_scores, na.rm = TRUE),
                    median_risk = median(risk_scores, na.rm = TRUE),
                    sd_risk = sd(risk_scores, na.rm = TRUE),
                    min_risk = min(risk_scores, na.rm = TRUE),
                    max_risk = max(risk_scores, na.rm = TRUE),
                    high_risk_count = sum(risk_scores >= 0.8, na.rm = TRUE),
                    high_risk_percentage = mean(risk_scores >= 0.8, na.rm = TRUE) * 100
                )
                
                # Pathogenicity distribution
                path_classes <- sapply(variants, function(v) {
                    if (!is.null(v$pathogenicity_class)) v$pathogenicity_class else "UNKNOWN"
                })
                path_dist <- as.list(table(path_classes))
                
                # Gene frequency
                genes <- sapply(variants, function(v) {
                    if (!is.null(v$gene_annotations$symbol)) v$gene_annotations$symbol else "UNKNOWN"
                })
                gene_freq <- sort(table(genes), decreasing = TRUE)
                top_genes <- as.list(head(gene_freq, 10))
                
                # Risk quartiles
                quartiles <- as.list(quantile(risk_scores, probs = c(0.25, 0.5, 0.75), na.rm = TRUE))
                names(quartiles) <- c("Q1", "Q2", "Q3")
                
                results <- list(
                    summary_statistics = stats,
                    pathogenicity_distribution = path_dist,
                    top_genes = top_genes,
                    risk_quartiles = quartiles,
                    analysis_method = "R"
                )
                
                return(toJSON(results, auto_unbox = TRUE, pretty = TRUE))
            }
            
            test_gene_pathogenicity_association <- function(variants_json) {
                variants <- fromJSON(variants_json)
                
                genes <- sapply(variants, function(v) {
                    if (!is.null(v$gene_annotations$symbol)) v$gene_annotations$symbol else "UNKNOWN"
                })
                pathogenicity <- sapply(variants, function(v) {
                    if (!is.null(v$pathogenicity_class)) v$pathogenicity_class else "UNKNOWN"
                })
                
                # Need at least 2 categories for chi-square
                if (length(unique(genes)) < 2 || length(unique(pathogenicity)) < 2) {
                    return(toJSON(list(
                        error = "Insufficient categories for chi-square test",
                        genes_unique = length(unique(genes)),
                        pathogenicity_unique = length(unique(pathogenicity))
                    ), auto_unbox = TRUE))
                }
                
                contingency <- table(genes, pathogenicity)
                
                # Chi-square test with Monte Carlo simulation for small samples
                test_result <- tryCatch({
                    chisq.test(contingency, simulate.p.value = TRUE, B = 2000)
                }, error = function(e) {
                    list(error = e$message)
                })
                
                if (is.list(test_result) && !is.null(test_result$error)) {
                    return(toJSON(test_result, auto_unbox = TRUE))
                }
                
                results <- list(
                    test = "Chi-Square Test of Independence",
                    statistic = unname(test_result$statistic),
                    p_value = test_result$p.value,
                    degrees_of_freedom = test_result$parameter,
                    significant = test_result$p.value < 0.05,
                    interpretation = ifelse(
                        test_result$p.value < 0.05,
                        "Significant association between gene and pathogenicity class",
                        "No significant association detected"
                    ),
                    analysis_method = "R"
                )
                
                return(toJSON(results, auto_unbox = TRUE, pretty = TRUE))
            }
        ''')
        
        self.r_analyze = robjects.r['analyze_variants']
        self.r_test_association = robjects.r['test_gene_pathogenicity_association']
    
    def analyze_variants(self, variants: List[Dict]) -> Dict[str, Any]:
        """Run R analysis on variants."""
        variants_json = json.dumps(variants)
        result_json = self.r_analyze(variants_json)[0]
        return json.loads(result_json)
    
    def test_association(self, variants: List[Dict]) -> Dict[str, Any]:
        """Run chi-square test via R."""
        variants_json = json.dumps(variants)
        result_json = self.r_test_association(variants_json)[0]
        return json.loads(result_json)


class VariantAnalyzer:
    """
    Main analyzer that consumes variants and performs statistical analysis.
    
    Uses R if available, otherwise falls back to Python.
    """
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self.connection: Optional[pika.BlockingConnection] = None
        self.channel = None
        self.batch: List[Dict] = []
        self.analysis_count = 0
        self.running = True
        
        # Initialize analyzer backend
        if R_AVAILABLE:
            try:
                self.analyzer = RAnalyzer()
                print("✓ Using R for statistical analysis")
            except Exception as e:
                print(f"⚠️  R initialization failed: {e}")
                print("   Falling back to Python analysis")
                self.analyzer = PythonAnalyzer()
        else:
            self.analyzer = PythonAnalyzer()
            print("✓ Using Python for statistical analysis")
        
        # Handle graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        print("\n⚠️  Shutdown signal received...")
        self.running = False
        if self.channel:
            self.channel.stop_consuming()
    
    def connect(self) -> None:
        """Connect to RabbitMQ."""
        credentials = pika.PlainCredentials(
            self.config.RABBITMQ_USER,
            self.config.RABBITMQ_PASS
        )
        parameters = pika.ConnectionParameters(
            host=self.config.RABBITMQ_HOST,
            port=self.config.RABBITMQ_PORT,
            credentials=credentials,
            heartbeat=600
        )
        
        try:
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            
            self.channel.queue_declare(
                queue=self.config.QUEUE_FOR_R,
                durable=True
            )
            self.channel.basic_qos(prefetch_count=self.config.R_ANALYSIS_BATCH_SIZE)
            
            print(f"✓ Connected to RabbitMQ")
            print(f"  Analysis batch size: {self.config.R_ANALYSIS_BATCH_SIZE}")
            
        except pika.exceptions.AMQPConnectionError as e:
            print(f"✗ Failed to connect to RabbitMQ: {e}")
            raise
    
    def _run_analysis(self) -> None:
        """Run analysis on current batch."""
        if not self.batch:
            return
        
        self.analysis_count += 1
        print(f"\n📊 Analysis #{self.analysis_count} ({len(self.batch)} variants)")
        print(f"   {'─'*40}")
        
        try:
            # Main statistical analysis
            results = self.analyzer.analyze_variants(self.batch)
            
            stats = results.get("summary_statistics", {})
            print(f"   📈 Summary Statistics:")
            print(f"      • Count: {stats.get('count', 0)}")
            print(f"      • Mean risk: {stats.get('mean_risk', 0):.4f}")
            print(f"      • Median risk: {stats.get('median_risk', 0):.4f}")
            print(f"      • Std dev: {stats.get('sd_risk', 0):.4f}")
            print(f"      • High risk: {stats.get('high_risk_count', 0)} ({stats.get('high_risk_percentage', 0):.1f}%)")
            
            # Pathogenicity distribution
            path_dist = results.get("pathogenicity_distribution", {})
            if path_dist:
                print(f"\n   🏷️  Pathogenicity Distribution:")
                for class_name, count in sorted(path_dist.items(), key=lambda x: -x[1]):
                    print(f"      • {class_name}: {count}")
            
            # Top genes
            top_genes = results.get("top_genes", {})
            if top_genes:
                print(f"\n   🧬 Top Genes:")
                for gene, count in list(top_genes.items())[:5]:
                    print(f"      • {gene}: {count}")
            
            # Optional: Association test
            if len(self.batch) >= 20:
                assoc = self.analyzer.test_association(self.batch)
                if "error" not in assoc:
                    print(f"\n   🔬 Chi-Square Test:")
                    print(f"      • Statistic: {assoc.get('statistic', 'N/A')}")
                    print(f"      • P-value: {assoc.get('p_value', 'N/A')}")
                    print(f"      • {assoc.get('interpretation', '')}")
            
            print(f"   {'─'*40}")
            print(f"   ✓ Analysis method: {results.get('analysis_method', 'unknown')}")
            
        except Exception as e:
            print(f"   ⚠ Analysis error: {e}")
        
        # Clear batch
        self.batch = []
    
    def callback(self, ch, method, properties, body) -> None:
        """Handle incoming processed variant."""
        try:
            variant = json.loads(body)
            self.batch.append(variant)
            
            # Analyze in batches
            if len(self.batch) >= self.config.R_ANALYSIS_BATCH_SIZE:
                self._run_analysis()
            
            ch.basic_ack(delivery_tag=method.delivery_tag)
            
        except json.JSONDecodeError as e:
            print(f"  ⚠ Invalid JSON: {e}")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
    
    def run(self) -> None:
        """Start consuming and analyzing variants."""
        print(f"\n{'='*60}")
        print(f"📊 Variant Statistical Analyzer")
        print(f"{'='*60}")
        
        self.connect()
        
        self.channel.basic_consume(
            queue=self.config.QUEUE_FOR_R,
            on_message_callback=self.callback
        )
        
        print(f"\n🎧 Listening on queue: {self.config.QUEUE_FOR_R}")
        print(f"   Press CTRL+C to exit\n")
        
        try:
            self.channel.start_consuming()
            
        except KeyboardInterrupt:
            pass
        
        finally:
            # Final analysis
            if self.batch:
                print(f"\n📊 Running final analysis...")
                self._run_analysis()
            
            print(f"\n{'='*60}")
            print(f"✓ Analyzer shutdown complete")
            print(f"  Total analyses performed: {self.analysis_count}")
            print(f"{'='*60}")
            
            if self.connection and self.connection.is_open:
                self.connection.close()


def main():
    """CLI entry point."""
    analyzer = VariantAnalyzer()
    analyzer.run()


if __name__ == "__main__":
    main()
