terraform {
  required_version = ">= 1.3.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  # Optional: store state remotely in S3
  # backend "s3" {
  #   bucket = "your-terraform-state-bucket"
  #   key    = "genomic-pipeline/terraform.tfstate"
  #   region = "us-east-1"
  # }
}

provider "aws" {
  region = var.aws_region
}

# ─────────────────────────────────────────
# S3 Bucket — pipeline artifact storage
# ─────────────────────────────────────────
resource "aws_s3_bucket" "pipeline" {
  bucket = var.s3_bucket_name

  tags = {
    Project     = "genomic-pipeline"
    Environment = var.environment
  }
}

resource "aws_s3_bucket_versioning" "pipeline" {
  bucket = aws_s3_bucket.pipeline.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "pipeline" {
  bucket = aws_s3_bucket.pipeline.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "pipeline" {
  bucket = aws_s3_bucket.pipeline.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "pipeline" {
  bucket = aws_s3_bucket.pipeline.id

  rule {
    id     = "expire-old-versions"
    status = "Enabled"

    noncurrent_version_expiration {
      noncurrent_days = 90
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

# ─────────────────────────────────────────
# IAM Role — Lambda execution
# ─────────────────────────────────────────
data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda_exec" {
  name               = "${var.lambda_function_name}-exec-role"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json

  tags = {
    Project     = "genomic-pipeline"
    Environment = var.environment
  }
}

resource "aws_iam_role_policy_attachment" "lambda_basic_logs" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

data "aws_iam_policy_document" "lambda_s3_access" {
  statement {
    sid     = "AllowObjectAccess"
    actions = ["s3:GetObject", "s3:PutObject"]
    resources = [
      "${aws_s3_bucket.pipeline.arn}/*",
    ]
  }

  statement {
    sid       = "AllowBucketList"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.pipeline.arn]
  }
}

resource "aws_iam_role_policy" "lambda_s3" {
  name   = "${var.lambda_function_name}-s3-policy"
  role   = aws_iam_role.lambda_exec.id
  policy = data.aws_iam_policy_document.lambda_s3_access.json
}

# ─────────────────────────────────────────
# Lambda Function — genomic pipeline handler
# ─────────────────────────────────────────
resource "aws_lambda_function" "pipeline" {
  function_name = var.lambda_function_name
  role          = aws_iam_role.lambda_exec.arn
  runtime       = "python3.10"
  handler       = "main.handler"

  # Placeholder zip — CI/CD (deploy-all.yml) updates the code on every push
  filename         = "${path.module}/placeholder.zip"
  source_code_hash = filebase64sha256("${path.module}/placeholder.zip")

  timeout     = 300
  memory_size = 512

  # Limit concurrent executions to prevent runaway invocations
  reserved_concurrent_executions = 10

  # Enable X-Ray tracing for observability
  tracing_config {
    mode = "Active"
  }

  environment {
    variables = {
      ENVIRONMENT = var.environment
      S3_BUCKET   = aws_s3_bucket.pipeline.id
      NUM_WORKERS = "4"
      BATCH_SIZE  = "20"
    }
  }

  tags = {
    Project     = "genomic-pipeline"
    Environment = var.environment
  }
}

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${aws_lambda_function.pipeline.function_name}"
  retention_in_days = 14

  tags = {
    Project     = "genomic-pipeline"
    Environment = var.environment
  }
}