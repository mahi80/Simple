terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "lake" {
  bucket = var.lake_bucket_name
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "lake" {
  bucket = aws_s3_bucket.lake.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_glue_catalog_database" "enterprise" {
  name = var.glue_database_name
}

resource "aws_iam_role" "glue_crawler" {
  name = "${var.name_prefix}-glue-crawler"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "glue.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "glue_service" {
  role       = aws_iam_role.glue_crawler.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole"
}

resource "aws_iam_role_policy" "lake_read" {
  name = "${var.name_prefix}-lake-read"
  role = aws_iam_role.glue_crawler.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:ListBucket", "s3:GetBucketLocation"]
      Resource = [aws_s3_bucket.lake.arn]
      }, {
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = [
        "${aws_s3_bucket.lake.arn}/raw/*",
        "${aws_s3_bucket.lake.arn}/silver/*",
        "${aws_s3_bucket.lake.arn}/gold/*",
      ]
    }]
  })
}

resource "aws_glue_crawler" "raw_events" {
  name          = "${var.name_prefix}-raw-events"
  role          = aws_iam_role.glue_crawler.arn
  database_name = aws_glue_catalog_database.enterprise.name
  table_prefix  = "raw_"
  schedule      = var.glue_crawler_schedule != "" ? var.glue_crawler_schedule : null

  s3_target {
    path = "s3://${aws_s3_bucket.lake.bucket}/raw/"
  }

  schema_change_policy {
    delete_behavior = "LOG"
    update_behavior = "UPDATE_IN_DATABASE"
  }

  depends_on = [aws_iam_role_policy_attachment.glue_service, aws_iam_role_policy.lake_read]
}

resource "aws_msk_serverless_cluster" "events" {
  count        = var.enable_msk_serverless ? 1 : 0
  cluster_name = "${var.name_prefix}-events"

  vpc_config {
    subnet_ids         = var.msk_subnet_ids
    security_group_ids = var.msk_security_group_ids
  }

  client_authentication {
    sasl {
      iam {
        enabled = true
      }
    }
  }

  lifecycle {
    precondition {
      condition     = length(var.msk_subnet_ids) >= 2 && length(var.msk_security_group_ids) >= 1
      error_message = "MSK Serverless requires at least two private subnets and one security group."
    }
  }
}

resource "aws_iam_policy" "msk_client" {
  count       = var.enable_msk_serverless ? 1 : 0
  name        = "${var.name_prefix}-msk-client"
  description = "Produce and consume events on the enterprise MSK Serverless cluster."
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["kafka-cluster:Connect", "kafka-cluster:DescribeCluster"]
      Resource = [aws_msk_serverless_cluster.events[0].arn]
      }, {
      Effect   = "Allow"
      Action   = [
        "kafka-cluster:DescribeTopic",
        "kafka-cluster:CreateTopic",
        "kafka-cluster:WriteData",
        "kafka-cluster:ReadData",
      ]
      Resource = [
        "${replace(aws_msk_serverless_cluster.events[0].arn, ":cluster/", ":topic/")}/*",
      ]
      }, {
      Effect   = "Allow"
      Action   = ["kafka-cluster:DescribeGroup", "kafka-cluster:AlterGroup"]
      Resource = [
        "${replace(aws_msk_serverless_cluster.events[0].arn, ":cluster/", ":group/")}/*",
      ]
    }]
  })
}
