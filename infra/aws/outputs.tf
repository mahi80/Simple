output "lake_bucket" {
  value = aws_s3_bucket.lake.bucket
}

output "glue_database" {
  value = aws_glue_catalog_database.enterprise.name
}

output "glue_crawler_name" {
  value = aws_glue_crawler.raw_events.name
}

output "msk_bootstrap_brokers_sasl_iam" {
  value     = var.enable_msk_serverless ? aws_msk_serverless_cluster.events[0].bootstrap_brokers_sasl_iam : null
  sensitive = true
}

output "msk_client_policy_arn" {
  value = var.enable_msk_serverless ? aws_iam_policy.msk_client[0].arn : null
}

output "glue_silver_job_name" {
  value = aws_glue_job.raw_to_silver.name
}

output "glue_silver_crawler_name" {
  value = aws_glue_crawler.silver_events.name
}

output "lake_ingest_policy_arn" {
  value = aws_iam_policy.lake_ingest.arn
}

output "glue_gold_job_name" {
  value = aws_glue_job.silver_to_gold.name
}

output "glue_gold_crawler_name" {
  value = aws_glue_crawler.gold_metrics.name
}
