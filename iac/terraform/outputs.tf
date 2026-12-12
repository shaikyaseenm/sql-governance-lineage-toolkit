output "curated_bucket_name" {
  value       = aws_s3_bucket.curated_lakehouse.bucket
  description = "Governed S3 lakehouse bucket name."
}

output "kms_key_arn" {
  value       = aws_kms_key.lakehouse_cmk.arn
  description = "KMS key ARN enforcing encryption at rest."
}
