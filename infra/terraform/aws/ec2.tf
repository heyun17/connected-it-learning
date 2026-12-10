data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }

  dynamic "filter" {
    for_each = var.ubuntu_ami_id == null ? [] : [var.ubuntu_ami_id]

    content {
      name   = "image-id"
      values = [filter.value]
    }
  }
}

resource "aws_instance" "app" {
  lifecycle {
    ignore_changes = [
      associate_public_ip_address,
      user_data
    ]
  }

  user_data                   = file("${path.module}/bootstrap-ec2.sh")
  user_data_replace_on_change = false
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = "t3.medium"
  subnet_id                   = aws_subnet.public["primary"].id
  vpc_security_group_ids      = [aws_security_group.app.id]
  iam_instance_profile        = aws_iam_instance_profile.app.name
  associate_public_ip_address = false
  monitoring                  = false

  credit_specification {
    cpu_credits = "standard"
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 20
    encrypted             = true
    delete_on_termination = true
  }

  tags = { Name = "${local.name}-app" }

  depends_on = [
    aws_iam_role_policy_attachment.app_ssm,
    aws_route_table_association.public,
    aws_route.internet,
  ]
}

resource "aws_eip" "app" {
  domain = "vpc"

  tags = { Name = "${local.name}-app" }
}

resource "aws_eip_association" "app" {
  instance_id   = aws_instance.app.id
  allocation_id = aws_eip.app.id

  depends_on = [aws_route.internet]
}
