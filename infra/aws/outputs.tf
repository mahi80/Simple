output "lake_bucket" {
  value = aws_s3_bucket.lake.bucket
}

output "glue_database" {
  value = aws_glue_catalog_database.enterprise.name
}

output "glue_crawler_name" {
  value = aws_glue_crawler.raw_events.name
}
