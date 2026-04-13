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

## Infrastructure (Terraform)

The `terraform/` directory provisions all AWS resources the pipeline needs. It is designed to be applied once to bootstrap the environment; the CI/CD workflow then keeps the deployed code up to date.

### Resources Created

| Resource | Description |
|----------|-------------|
| `aws_s3_bucket` | Stores pipeline artifacts; versioning and AES-256 encryption enabled, public access blocked |
| `aws_iam_role` | Lambda execution role with least-privilege S3 and CloudWatch access |
| `aws_lambda_function` | Python 3.10 function (512 MB, 5-min timeout) that runs the pipeline handler |
| `aws_cloudwatch_log_group` | Log group for Lambda output (14-day retention) |

### Directory Layout

```
terraform/
├── main.tf                   # Provider, S3, IAM, Lambda, CloudWatch
├── variables.tf              # Input variable declarations
├── outputs.tf                # Useful resource identifiers after apply
├── terraform.tfvars.example  # Template — copy to terraform.tfvars
└── placeholder.zip           # Bootstrap zip replaced by CI/CD on first deploy
```

### Prerequisites

- [Terraform](https://developer.hashicorp.com/terraform/downloads) >= 1.3.0
- AWS credentials configured (`aws configure` or environment variables)

### First-Time Setup

```bash
cd terraform

# 1. Copy and fill in variable values
cp terraform.tfvars.example terraform.tfvars
# edit terraform.tfvars with your bucket name, region, etc.

# 2. Initialise providers
terraform init

# 3. Preview changes
terraform plan

# 4. Apply
terraform apply
```

After `apply` succeeds, copy the output values into your GitHub repository secrets so the CI/CD workflow can deploy to the resources Terraform just created:

```
s3_bucket_name       → AWS_S3_BUCKET
lambda_function_name → AWS_LAMBDA_FUNCTION
```

### Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `aws_region` | `us-east-1` | AWS region for all resources |
| `environment` | `dev` | Deployment environment (`dev`, `staging`, `prod`) |
| `s3_bucket_name` | *(required)* | Globally unique S3 bucket name |
| `lambda_function_name` | `genomic-pipeline` | Lambda function name |

### Outputs

| Output | Description |
|--------|-------------|
| `s3_bucket_name` | Bucket name to use as `AWS_S3_BUCKET` secret |
| `s3_bucket_arn` | Full ARN of the bucket |
| `lambda_function_name` | Function name to use as `AWS_LAMBDA_FUNCTION` secret |
| `lambda_function_arn` | Full ARN of the Lambda function |
| `lambda_log_group` | CloudWatch log group path for tailing logs |

### Tear Down

```bash
terraform destroy
```

> **Note:** Destroying the S3 bucket will fail if it contains objects. Empty the bucket first:
> ```bash
> aws s3 rm s3://<your-bucket-name> --recursive
> ```

---

## CI/CD Pipeline

This project uses GitHub Actions for automated testing, containerization, and deployment. The workflow is defined in `.github/workflows/deploy-all.yml` and triggers on every push or pull request to `main`.

### Workflow Overview

```
push / PR to main
       │
       ▼
┌─────────────────┐
│  build-and-test │  ← Python 3.10, pip install, pytest
└────────┬────────┘
         │ (on success)
    ┌────┴─────┬──────────────┬──────────────────┐
    ▼          ▼              ▼                  ▼
Docker Hub   GHCR        AWS Deploy        GitHub Pages
(image)     (image)    (S3 + Lambda)      (docs site)
```

### Jobs

| Job | Description |
|-----|-------------|
| `build-and-test` | Installs dependencies and runs the full pytest suite |
| `push-to-docker-hub` | Builds the Docker image and pushes to Docker Hub |
| `push-to-ghcr` | Builds and pushes image to GitHub Container Registry |
| `deploy-to-aws` | Uploads project files to S3 and updates the Lambda function |
| `deploy-to-github-pages` | Generates and publishes documentation to GitHub Pages |

### Required Secrets

Configure these in **Settings → Secrets and variables → Actions** in your GitHub repository:

| Secret | Description |
|--------|-------------|
| `DOCKERHUB_USERNAME` | Your Docker Hub username |
| `DOCKERHUB_TOKEN` | Docker Hub access token |
| `AWS_ACCESS_KEY_ID` | AWS IAM access key |
| `AWS_SECRET_ACCESS_KEY` | AWS IAM secret key |
| `AWS_S3_BUCKET` | Target S3 bucket name |
| `AWS_LAMBDA_FUNCTION` | Lambda function name to update |

> `GITHUB_TOKEN` is provided automatically by GitHub Actions — no setup needed.

### Pulling the Docker Image

```bash
# From Docker Hub
docker pull <your-dockerhub-username>/genomic-pipeline:latest

# From GitHub Container Registry
docker pull ghcr.io/<github-org-or-user>/genomic-pipeline:latest

# Run the container
docker run --rm genomic-pipeline:latest python main.py demo
```

---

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
