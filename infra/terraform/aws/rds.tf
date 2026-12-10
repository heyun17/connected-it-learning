resource "aws_db_subnet_group" "database" {
  name       = local.name
  subnet_ids = [for subnet in aws_subnet.private : subnet.id]

  depends_on = [aws_route_table_association.private]
}

resource "aws_db_instance" "database" {
  identifier                  = local.name
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = "db.t4g.micro"
  db_name                     = "connected_it_learning"
  username                    = "connected_admin"
  manage_master_user_password = true
  port                        = 5432

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  availability_zone      = var.availability_zones.primary
  multi_az               = false
  publicly_accessible    = false
  db_subnet_group_name   = aws_db_subnet_group.database.name
  vpc_security_group_ids = [aws_security_group.database.id]

  auto_minor_version_upgrade = true
  backup_retention_period    = 7
  copy_tags_to_snapshot      = true
  deletion_protection        = true
  skip_final_snapshot        = false
  final_snapshot_identifier  = "${local.name}-final"

  lifecycle {
    prevent_destroy = true
  }
}
