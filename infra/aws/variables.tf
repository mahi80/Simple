variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "name_prefix" {
  type    = string
  default = "enterprise-intelligence"
}

variable "lake_bucket_name" {
  description = "Globally unique S3 bucket name for the enterprise data lake."
  type        = string
}

variable "glue_database_name" {
  type    = string
  default = "enterprise_lake"
}
