#!/usr/bin/env python3
"""
Genomic Variant Analysis Pipeline - Main Entry Point

A distributed system for fetching, processing, and analyzing genetic variants
from NCBI ClinVar using message queues and parallel processing.

Architecture:
    NCBI ClinVar → RabbitMQ → Parallel Python Workers → R Statistical Analysis

Components:
    - Producer: Fetches variants from NCBI and publishes to queue
    - Processor: Parallel processing with multiprocessing
    - Analyzer: Statistical analysis (R or Python fallback)

Usage:
    python main.py producer     # Fetch from NCBI, publish to queue
    python main.py processor    # Process variants in parallel
    python main.py analyzer     # Run statistical analysis
    python main.py demo         # Run a quick demonstration
    python main.py status       # Check RabbitMQ queue status

Examples:
    # Start processing pipeline (run each in separate terminal)
    python main.py processor
    python main.py analyzer
    python main.py producer --disease "lung cancer" --max-results 100

    # Quick demo
    python main.py demo
"""
import sys
import argparse
import asyncio
import time
from typing import Optional


def check_rabbitmq_connection() -> bool:
    """Check if RabbitMQ is accessible."""
    try:
        import pika
        from config.settings import get_config
        
        config = get_config()
        credentials = pika.PlainCredentials(
            config.RABBITMQ_USER,
            config.RABBITMQ_PASS
        )
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(
                host=config.RABBITMQ_HOST,
                port=config.RABBITMQ_PORT,
                credentials=credentials,
                socket_timeout=5
            )
        )
        connection.close()
        return True
    except Exception:
        return False


def get_queue_status() -> dict:
    """Get status of all queues."""
    try:
        import pika
        from config.settings import get_config
        
        config = get_config()
        credentials = pika.PlainCredentials(
            config.RABBITMQ_USER,
            config.RABBITMQ_PASS
        )
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(
                host=config.RABBITMQ_HOST,
                port=config.RABBITMQ_PORT,
                credentials=credentials
            )
        )
        channel = connection.channel()
        
        queues = [
            config.QUEUE_RAW_VARIANTS,
            config.QUEUE_FOR_R
        ]
        
        status = {}
        for queue_name in queues:
            try:
                result = channel.queue_declare(queue=queue_name, passive=True)
                status[queue_name] = {
                    "message_count": result.method.message_count,
                    "consumer_count": result.method.consumer_count
                }
            except Exception:
                status[queue_name] = {"error": "Queue not found"}
        
        connection.close()
        return status
        
    except Exception as e:
        return {"error": str(e)}


def run_producer(disease: str = "breast cancer", max_results: int = 50):
    """Run the NCBI data producer."""
    from producer.ncbi_fetcher import NCBIVariantProducer
    from config.settings import get_config
    
    config = get_config()
    producer = NCBIVariantProducer(config)
    asyncio.run(producer.run(disease=disease, max_results=max_results))


def run_processor():
    """Run the parallel Python processor."""
    from consumer.variant_processor import ParallelVariantProcessor
    from config.settings import get_config
    
    config = get_config()
    processor = ParallelVariantProcessor(config)
    processor.run()


def run_analyzer():
    """Run the statistical analyzer."""
    from consumer.r_analyzer import VariantAnalyzer
    from config.settings import get_config
    
    config = get_config()
    analyzer = VariantAnalyzer(config)
    analyzer.run()


def run_demo():
    """Run a quick demonstration of the pipeline."""
    from multiprocessing import Process
    import time
    
    print("""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║                                                                   ║
    ║     🧬 GENOMIC VARIANT ANALYSIS PIPELINE - DEMO MODE             ║
    ║                                                                   ║
    ║     Architecture:                                                 ║
    ║     NCBI ClinVar → RabbitMQ → Python (Parallel) → R Analytics    ║
    ║                                                                   ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """)
    
    # Check RabbitMQ
    print("🔍 Checking RabbitMQ connection...")
    if not check_rabbitmq_connection():
        print("✗ Cannot connect to RabbitMQ!")
        print("\n  Please start RabbitMQ first:")
        print("  $ docker-compose up -d")
        print("\n  Then wait a few seconds and try again.")
        return
    print("✓ RabbitMQ is running\n")
    
    # Start consumers in background
    print("🚀 Starting pipeline components...")
    
    processor_process = Process(target=run_processor)
    analyzer_process = Process(target=run_analyzer)
    
    processor_process.start()
    print("   ✓ Variant processor started")
    
    analyzer_process.start()
    print("   ✓ Statistical analyzer started")
    
    # Wait for consumers to connect
    time.sleep(3)
    
    # Run producer
    print("\n" + "="*60)
    print("📡 Fetching variants from NCBI ClinVar...")
    print("="*60 + "\n")
    
    try:
        run_producer(disease="breast cancer", max_results=30)
    except Exception as e:
        print(f"Producer error: {e}")
    
    # Wait for processing
    print("\n⏳ Waiting for processing to complete...")
    time.sleep(8)
    
    # Cleanup
    print("\n🛑 Stopping components...")
    processor_process.terminate()
    analyzer_process.terminate()
    
    processor_process.join(timeout=2)
    analyzer_process.join(timeout=2)
    
    print("""
    ╔═══════════════════════════════════════════════════════════════════╗
    ║                                                                   ║
    ║     ✅ DEMO COMPLETE!                                            ║
    ║                                                                   ║
    ║     What happened:                                                ║
    ║     1. Fetched variants from NCBI ClinVar database               ║
    ║     2. Published to RabbitMQ message queue                        ║
    ║     3. Processed in parallel using Python multiprocessing         ║
    ║     4. Performed statistical analysis                             ║
    ║                                                                   ║
    ║     To run manually:                                              ║
    ║     Terminal 1: python main.py processor                         ║
    ║     Terminal 2: python main.py analyzer                          ║
    ║     Terminal 3: python main.py producer -d "lung cancer" -n 100  ║
    ║                                                                   ║
    ╚═══════════════════════════════════════════════════════════════════╝
    """)


def show_status():
    """Show pipeline status."""
    print("\n📊 Pipeline Status")
    print("="*50)
    
    # RabbitMQ
    print("\n🐰 RabbitMQ:")
    if check_rabbitmq_connection():
        print("   Status: ✓ Connected")
        
        status = get_queue_status()
        print("\n   Queues:")
        for queue_name, info in status.items():
            if "error" in info:
                print(f"   • {queue_name}: {info['error']}")
            else:
                print(f"   • {queue_name}:")
                print(f"     Messages: {info['message_count']}")
                print(f"     Consumers: {info['consumer_count']}")
    else:
        print("   Status: ✗ Not connected")
        print("   Run: docker-compose up -d")
    
    print("\n" + "="*50)


def main():
    """Main entry point with CLI argument parsing."""
    parser = argparse.ArgumentParser(
        description="Genomic Variant Analysis Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py demo                         # Quick demonstration
  python main.py producer -d "lung cancer"    # Fetch lung cancer variants
  python main.py processor                    # Start parallel processor
  python main.py analyzer                     # Start statistical analyzer
  python main.py status                       # Check queue status
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Producer command
    producer_parser = subparsers.add_parser(
        "producer",
        help="Fetch variants from NCBI and publish to queue"
    )
    producer_parser.add_argument(
        "-d", "--disease",
        default="breast cancer",
        help="Disease to search for (default: breast cancer)"
    )
    producer_parser.add_argument(
        "-n", "--max-results",
        type=int,
        default=50,
        help="Maximum variants to fetch (default: 50)"
    )
    
    # Processor command
    subparsers.add_parser(
        "processor",
        help="Process variants in parallel"
    )
    
    # Analyzer command
    subparsers.add_parser(
        "analyzer",
        help="Run statistical analysis"
    )
    
    # Demo command
    subparsers.add_parser(
        "demo",
        help="Run a quick demonstration"
    )
    
    # Status command
    subparsers.add_parser(
        "status",
        help="Check pipeline status"
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        print("\n💡 Tip: Run 'python main.py demo' for a quick demonstration")
        return
    
    # Execute command
    if args.command == "producer":
        run_producer(disease=args.disease, max_results=args.max_results)
    elif args.command == "processor":
        run_processor()
    elif args.command == "analyzer":
        run_analyzer()
    elif args.command == "demo":
        run_demo()
    elif args.command == "status":
        show_status()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
