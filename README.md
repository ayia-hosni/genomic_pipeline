# 🧬 Genomic Variant Analysis Pipeline

A distributed system for fetching, processing, and analyzing genetic variants from NCBI ClinVar using message queues and parallel processing.

## Architecture

```
┌─────────────────┐     ┌────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   NCBI ClinVar  │────▶│  RabbitMQ  │────▶│  Python Workers  │────▶│  R / Statistics │
│   (Data Source) │     │  (Broker)  │     │  (Parallel)      │     │  (Analysis)     │
└─────────────────┘     └────────────┘     └──────────────────┘     └─────────────────┘
     Producer              Queue              Processor                Analyzer
```

## Technologies Demonstrated

| Technology | Usage |
|------------|-------|
| **RabbitMQ** | Message broker for decoupling components |
| **asyncio/aiohttp** | Async I/O for NCBI API calls |
| **multiprocessing** | Parallel CPU-bound processing |
| **rpy2** | Python-R integration for statistics |
| **NCBI E-utilities** | Fetching clinical variant data |

## Quick Start

### 1. Prerequisites

- Python 3.10+
- Docker & Docker Compose
- (Optional) R 4.0+ with jsonlite package

### 2. Setup

```bash
# Clone/download the project
cd genomic_pipeline

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start RabbitMQ
docker-compose up -d

# Wait for RabbitMQ to start (about 10 seconds)
sleep 10
```

### 3. Run Demo

```bash
python main.py demo
```

This will:
1. Start all components
2. Fetch 30 breast cancer variants from NCBI
3. Process them in parallel
4. Run statistical analysis
5. Display results

### 4. Manual Operation

Run each component in a separate terminal:

```bash
# Terminal 1: Start processor
python main.py processor

# Terminal 2: Start analyzer
python main.py analyzer

# Terminal 3: Fetch data
python main.py producer --disease "lung cancer" --max-results 100
```

## Project Structure

```
genomic_pipeline/
├── config/
│   └── settings.py          # Configuration management
├── producer/
│   └── ncbi_fetcher.py      # NCBI data fetching (async)
├── consumer/
│   ├── variant_processor.py  # Parallel processing
│   └── r_analyzer.py         # Statistical analysis
├── shared/
│   └── models.py            # Data models
├── r_scripts/
│   └── variant_analysis.R   # R analysis functions
├── docker-compose.yml       # RabbitMQ container
├── requirements.txt         # Python dependencies
├── main.py                  # CLI entry point
└── README.md
```

## Commands

| Command | Description |
|---------|-------------|
| `python main.py demo` | Run quick demonstration |
| `python main.py producer -d "disease" -n 100` | Fetch variants |
| `python main.py processor` | Start parallel processor |
| `python main.py analyzer` | Start statistical analyzer |
| `python main.py status` | Check queue status |

## Configuration

Environment variables (or edit `config/settings.py`):

```bash
export NCBI_EMAIL="your_email@example.com"  # Required by NCBI
export NCBI_API_KEY="your_api_key"          # Optional: faster rate limit
export RABBITMQ_HOST="localhost"
export RABBITMQ_USER="genomic"
export RABBITMQ_PASS="pipeline123"
export NUM_WORKERS="4"                       # Parallel workers
export BATCH_SIZE="20"                       # Processing batch size
```

## Accessing RabbitMQ Management

Open http://localhost:15672 in your browser:
- Username: `genomic`
- Password: `pipeline123`

## Setting Up R Integration (Optional)

For full R statistical analysis:

```bash
# Install R (Ubuntu/Debian)
sudo apt install r-base

# Install R packages
R -e "install.packages('jsonlite', repos='https://cran.r-project.org')"

# Install rpy2
pip install rpy2
```

If R is not available, the analyzer will use a Python fallback.

## What Each Component Does

### Producer (`ncbi_fetcher.py`)
- Searches NCBI ClinVar for disease-related variants
- Uses async HTTP for efficient I/O
- Publishes variants to RabbitMQ queue

### Processor (`variant_processor.py`)
- Consumes variants from queue
- Processes in parallel using `ProcessPoolExecutor`
- Calculates risk scores, classifications
- Annotates genes (mock database)
- Forwards to analysis queue

### Analyzer (`r_analyzer.py`)
- Consumes processed variants
- Runs statistical analysis (R or Python)
- Computes distributions, associations
- Reports results in real-time

## Sample Output

```
📊 Analysis #1 (20 variants)
   ─────────────────────────────────────────
   📈 Summary Statistics:
      • Count: 20
      • Mean risk: 0.6250
      • Median risk: 0.5000
      • Std dev: 0.2341
      • High risk: 5 (25.0%)

   🏷️  Pathogenicity Distribution:
      • HIGH_RISK: 5
      • MODERATE_RISK: 8
      • LOW_RISK: 4
      • BENIGN: 3

   🧬 Top Genes:
      • BRCA1: 6
      • BRCA2: 4
      • TP53: 3
```

## Concepts Learned

1. **Message Queues**: Decoupling producers and consumers
2. **Async Programming**: Non-blocking I/O with asyncio
3. **Parallel Processing**: CPU-bound task distribution
4. **Python-R Integration**: Using R for statistical analysis
5. **Bioinformatics APIs**: Working with NCBI E-utilities
6. **Queue Patterns**: Durable queues, acknowledgments, batching

## Troubleshooting

### RabbitMQ won't start
```bash
docker-compose down
docker-compose up -d
docker-compose logs rabbitmq
```

### Connection refused
Wait 10-15 seconds after starting RabbitMQ, or check:
```bash
python main.py status
```

### NCBI rate limiting
Set an API key for 10 req/sec (vs 3 without):
```bash
export NCBI_API_KEY="your_key"
```

## License

MIT License - Feel free to use for learning!

## Next Steps

Ideas to extend this project:
- Add Kafka instead of RabbitMQ
- Implement real gene annotation (HGNC, UniProt)
- Add a web dashboard with FastAPI
- Store results in PostgreSQL/MongoDB
- Add Celery for task scheduling
- Implement retry logic and dead letter queues
