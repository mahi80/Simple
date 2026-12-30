resource "aws_s3_object" "glue_silver_script" {
  bucket       = aws_s3_bucket.lake.id
  key          = "scripts/transform_raw_to_silver.py"
  source       = "${path.module}/../../jobs/glue/transform_raw_to_silver.py"
  source_hash  = filemd5("${path.module}/../../jobs/glue/transform_raw_to_silver.py")
  content_type = "text/x-python"
}

resource "aws_s3_object" "glue_gold_script" {
  bucket       = aws_s3_bucket.lake.id
  key          = "scripts/transform_silver_to_gold.py"
  source       = "${path.module}/../../jobs/glue/transform_silver_to_gold.py"
  source_hash  = filemd5("${path.module}/../../jobs/glue/transform_silver_to_gold.py")
  content_type = "text/x-python"
}

resource "aws_iam_role" "glue_etl" {
  name = "${var.name_prefix}-glue-etl"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "glue.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "glue_etl_service" {
  role       = aws_iam_role.glue_etl.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole"
}

resource "aws_iam_role_policy" "glue_etl_lake_access" {
  name = "${var.name_prefix}-glue-etl-lake-access"
  role = aws_iam_role.glue_etl.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetBucketLocation"]
        Resource = [aws_s3_bucket.lake.arn]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket", "s3:ListBucketMultipartUploads"]
        Resource = [aws_s3_bucket.lake.arn]
        Condition = {
          StringLike = {
            "s3:prefix" = ["raw/*", "silver/*", "gold/*", "scripts/*", "quarantine/*"]
          }
        }
      },
      {
        Effect = "Allow"
        Action = ["s3:GetObject"]
        Resource = [
          "${aws_s3_bucket.lake.arn}/raw/*",
          "${aws_s3_bucket.lake.arn}/scripts/*",
          "${aws_s3_bucket.lake.arn}/silver/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:AbortMultipartUpload",
          "s3:ListMultipartUploadParts"
        ]
        Resource = ["${aws_s3_bucket.lake.arn}/silver/*", "${aws_s3_bucket.lake.arn}/gold/*", "${aws_s3_bucket.lake.arn}/quarantine/*"]
      }
    ]
  })
}

resource "aws_glue_job" "raw_to_silver" {
  name              = "${var.name_prefix}-raw-to-silver"
  role_arn          = aws_iam_role.glue_etl.arn
  glue_version      = "6.0"
  description       = "Validate and deduplicate raw enterprise events into tenant/date-partitioned Silver Parquet."
  max_retries       = 0
  timeout           = 60
  worker_type       = "G.1X"
  number_of_workers = 2

  command {
    name            = "glueetl"
    script_location = "s3://${aws_s3_bucket.lake.bucket}/${aws_s3_object.glue_silver_script.key}"
    python_version  = "3"
  }

  default_arguments = {
    "--job-language"                     = "python"
    "--enable-metrics"                   = "true"
    "--enable-observability-metrics"     = "true"
    "--enable-continuous-cloudwatch-log" = "true"
    "--input-path"                       = "s3://${aws_s3_bucket.lake.bucket}/raw/"
    "--output-path"                      = "s3://${aws_s3_bucket.lake.bucket}/silver/enterprise_records/"
    "--quarantine-path"                  = "s3://${aws_s3_bucket.lake.bucket}/quarantine/raw_to_silver/"
  }

  execution_property {
    max_concurrent_runs = 1
  }

  depends_on = [
    aws_iam_role_policy_attachment.glue_etl_service,
    aws_iam_role_policy.glue_etl_lake_access,
    aws_s3_object.glue_silver_script,
  ]
}

resource "aws_glue_crawler" "silver_events" {
  name          = "${var.name_prefix}-silver-events"
  role          = aws_iam_role.glue_crawler.arn
  database_name = aws_glue_catalog_database.enterprise.name
  table_prefix  = "silver_"
  schedule      = var.glue_crawler_schedule != "" ? var.glue_crawler_schedule : null

  s3_target {
    path = "s3://${aws_s3_bucket.lake.bucket}/silver/enterprise_records/"
  }

  schema_change_policy {
    delete_behavior = "LOG"
    update_behavior = "UPDATE_IN_DATABASE"
  }

  depends_on = [aws_iam_role_policy_attachment.glue_service, aws_iam_role_policy.lake_read]
}

resource "aws_glue_job" "silver_to_gold" {
  name              = "${var.name_prefix}-silver-to-gold"
  role_arn          = aws_iam_role.glue_etl.arn
  glue_version      = "6.0"
  description       = "Create tenant-scoped daily source and event-type aggregates from Silver Parquet."
  max_retries       = 0
  timeout           = 60
  worker_type       = "G.1X"
  number_of_workers = 2

  command {
    name            = "glueetl"
    script_location = "s3://${aws_s3_bucket.lake.bucket}/${aws_s3_object.glue_gold_script.key}"
    python_version  = "3"
  }

  default_arguments = {
    "--job-language"                     = "python"
    "--enable-metrics"                   = "true"
    "--enable-observability-metrics"     = "true"
    "--enable-continuous-cloudwatch-log" = "true"
    "--input-path"                       = "s3://${aws_s3_bucket.lake.bucket}/silver/enterprise_records/"
    "--output-path"                      = "s3://${aws_s3_bucket.lake.bucket}/gold/daily_event_metrics/"
    "--quarantine-path"                  = "s3://${aws_s3_bucket.lake.bucket}/quarantine/silver_to_gold/"
  }

  execution_property {
    max_concurrent_runs = 1
  }

  depends_on = [
    aws_iam_role_policy_attachment.glue_etl_service,
    aws_iam_role_policy.glue_etl_lake_access,
    aws_s3_object.glue_gold_script,
  ]
}

resource "aws_glue_crawler" "gold_metrics" {
  name          = "${var.name_prefix}-gold-metrics"
  role          = aws_iam_role.glue_crawler.arn
  database_name = aws_glue_catalog_database.enterprise.name
  table_prefix  = "gold_"
  schedule      = var.glue_crawler_schedule != "" ? var.glue_crawler_schedule : null

  s3_target {
    path = "s3://${aws_s3_bucket.lake.bucket}/gold/daily_event_metrics/"
  }

  schema_change_policy {
    delete_behavior = "LOG"
    update_behavior = "UPDATE_IN_DATABASE"
  }

  depends_on = [aws_iam_role_policy_attachment.glue_service, aws_iam_role_policy.lake_read]
}
