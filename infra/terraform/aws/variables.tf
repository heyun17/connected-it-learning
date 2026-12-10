variable "aws_account_id" {
  description = "ID of the bootcamp AWS account authorized to host production."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "aws_account_id must be a 12-digit AWS account ID."
  }
}

variable "availability_zones" {
  description = "Use the primary zone for both EC2 and single-AZ RDS."
  type = object({
    primary   = string
    secondary = string
  })
  default = {
    primary   = "ap-northeast-2a"
    secondary = "ap-northeast-2c"
  }

  validation {
    condition = (
      var.availability_zones.primary != var.availability_zones.secondary &&
      alltrue([for az in values(var.availability_zones) : can(regex("^ap-northeast-2[a-d]$", az))])
    )
    error_message = "Choose two distinct standard Availability Zones in ap-northeast-2."
  }
}

variable "ubuntu_ami_id" {
  description = "Optional pinned Canonical Ubuntu 24.04 LTS amd64 AMI ID for ap-northeast-2."
  type        = string
  default     = null

  validation {
    condition     = var.ubuntu_ami_id == null ? true : can(regex("^ami-[0-9a-f]{17}$", var.ubuntu_ami_id))
    error_message = "ubuntu_ami_id must be a valid AMI ID."
  }
}
