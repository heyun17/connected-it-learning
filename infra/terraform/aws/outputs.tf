output "app_instance_id" {
  description = "EC2 instance ID for Session Manager."
  value       = aws_instance.app.id
}

output "app_public_ipv4" {
  description = "Stable public IPv4 address for the application DNS record."
  value       = aws_eip.app.public_ip
}

output "app_ami_id" {
  description = "Canonical Ubuntu AMI selected by this configuration."
  value       = aws_instance.app.ami
}

output "database_host" {
  description = "Private PostgreSQL hostname for TLS hostname verification."
  value       = aws_db_instance.database.address
}

output "database_name" {
  description = "Name of the application database."
  value       = aws_db_instance.database.db_name
}

output "database_master_secret_arn" {
  description = "ARN of the RDS-managed administrator secret. The application needs a separate database user."
  value       = aws_db_instance.database.master_user_secret[0].secret_arn
}

output "backup_uri" {
  description = "Use this prefix when writing logical backups from the EC2 host."
  value       = "s3://${aws_s3_bucket.backups.bucket}/postgresql/"
}
