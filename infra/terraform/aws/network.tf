locals {
  name = "connected-it-learning"
  subnets = {
    primary = {
      public_cidr  = "10.24.0.0/24"
      private_cidr = "10.24.10.0/24"
    }
    secondary = {
      public_cidr  = "10.24.1.0/24"
      private_cidr = "10.24.11.0/24"
    }
  }
}

resource "aws_vpc" "production" {
  cidr_block           = "10.24.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = local.name }
}

resource "aws_internet_gateway" "production" {
  vpc_id = aws_vpc.production.id

  tags = { Name = local.name }
}

resource "aws_subnet" "public" {
  for_each = local.subnets

  vpc_id                  = aws_vpc.production.id
  availability_zone       = var.availability_zones[each.key]
  cidr_block              = each.value.public_cidr
  map_public_ip_on_launch = false

  tags = { Name = "${local.name}-public-${each.key}" }
}

resource "aws_subnet" "private" {
  for_each = local.subnets

  vpc_id                  = aws_vpc.production.id
  availability_zone       = var.availability_zones[each.key]
  cidr_block              = each.value.private_cidr
  map_public_ip_on_launch = false

  tags = { Name = "${local.name}-private-${each.key}" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.production.id

  tags = { Name = "${local.name}-public" }
}

resource "aws_route" "internet" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.production.id
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.production.id

  tags = { Name = "${local.name}-private" }
}

resource "aws_route_table_association" "public" {
  for_each = aws_subnet.public

  subnet_id      = each.value.id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table_association" "private" {
  for_each = aws_subnet.private

  subnet_id      = each.value.id
  route_table_id = aws_route_table.private.id
}
