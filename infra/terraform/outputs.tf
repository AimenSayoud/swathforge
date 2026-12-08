output "bucket_name" {
  description = "Provisioned S3 bucket name for COGs and Zarr cubes."
  value       = aws_s3_bucket.eo_artifacts.bucket
}

output "bucket_arn" {
  description = "ARN of the EO artifact bucket."
  value       = aws_s3_bucket.eo_artifacts.arn
}

output "rw_policy_arn" {
  description = "ARN of the least-privilege IAM policy scoped to cogs/* and zarr/*."
  value       = aws_iam_policy.eo_rw.arn
}
