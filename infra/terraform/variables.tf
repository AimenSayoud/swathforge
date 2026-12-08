variable "aws_region" {
  description = "AWS region for the Cloud-Native EO artifact store."
  type        = string
  default     = "eu-central-1"
}

variable "bucket_name" {
  description = "Globally unique S3 bucket name for COGs and Zarr cubes."
  type        = string
  default     = "eo-cloud-atlas-artifacts-eu"
}

variable "environment" {
  description = "Deployment environment label."
  type        = string
  default     = "dev"
}

variable "allowed_cors_origins" {
  description = "Origins permitted to issue HTTP Range requests against stored COGs."
  type        = list(string)
  default     = ["http://localhost:3000", "https://aimensayoud.github.io"]
}
