output "state_bucket" {
  description = "S3 bucket for the bootstrap and production Terraform state."
  value       = aws_s3_bucket.state.bucket
}
