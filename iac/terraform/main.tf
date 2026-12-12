# Reference Terraform IaC for Governed Cloud Data Lake Storage & RBAC
# NOTE: Declarative reference template illustrating least-privilege cloud IAM & KMS encryption.
# Not applied to a live cloud subscription during local verification.

terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_kms_key" "lakehouse_cmk" {
  description             = "Customer-managed KMS key for governed lakehouse encryption"
  deletion_window_in_days = 30
  enable_key_rotation     = true
}

resource "aws_s3_bucket" "curated_lakehouse" {
  bucket = "${var.project_prefix}-${var.environment}-curated-lakehouse"
}

resource "aws_s3_bucket_public_access_block" "curated_lakehouse" {
  bucket                  = aws_s3_bucket.curated_lakehouse.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "curated_lakehouse" {
  bucket = aws_s3_bucket.curated_lakehouse.id
  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.lakehouse_cmk.arn
      sse_algorithm     = "aws:kms"
    }
  }
}

resource "aws_iam_role" "analytics_reader" {
  name = "${var.project_prefix}-${var.environment}-analytics-reader"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "glue.amazonaws.com" }
    }]
  })
}
