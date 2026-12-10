terraform {
  backend "s3" {
    region       = "ap-northeast-2"
    key          = "production/terraform.tfstate"
    encrypt      = true
    use_lockfile = true
  }
}
