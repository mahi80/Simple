resource "aws_iam_policy" "lake_ingest" {
  name        = "${var.name_prefix}-lake-ingest"
  description = "Allow the application workload to land normalized raw enterprise events in the data lake."
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = [aws_s3_bucket.lake.arn]
        Condition = {
          StringLike = {
            "s3:prefix" = ["raw/*"]
          }
        }
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = ["${aws_s3_bucket.lake.arn}/raw/*"]
      }
    ]
  })
}
