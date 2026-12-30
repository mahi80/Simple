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

variable "enable_msk_serverless" {
  description = "Create an IAM-authenticated MSK Serverless cluster in the supplied VPC."
  type        = bool
  default     = false
}

variable "msk_subnet_ids" {
  description = "Private subnet IDs in at least two Availability Zones when MSK is enabled."
  type        = list(string)
  default     = []
}

variable "msk_security_group_ids" {
  description = "Security groups that permit application access to the MSK cluster."
  type        = list(string)
  default     = []
}

variable "glue_crawler_schedule" {
  description = "AWS Glue cron schedule; set an empty string to disable scheduled crawls."
  type        = string
  default     = "cron(0 */6 * * ? *)"
}
