variable "aws_region" {
  description = "AWS region to deploy resources into"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be one of: dev, staging, prod"
  }
}

variable "s3_bucket_name" {
  description = "Globally unique name for the S3 bucket storing pipeline artifacts"
  type        = string
}

variable "lambda_function_name" {
  description = "Name of the Lambda function that runs the pipeline handler"
  type        = string
  default     = "genomic-pipeline"
}