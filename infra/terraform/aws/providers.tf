provider "aws" {
  region              = "ap-northeast-2"
  allowed_account_ids = [var.aws_account_id]

  default_tags {
    tags = {
      Project     = "connected-it-learning"
      Environment = "production"
      ManagedBy   = "terraform"
    }
  }
}
