terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "eo_artifacts" {
  bucket = var.bucket_name

  tags = {
    Project     = "eo-cloud-atlas"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_s3_bucket_public_access_block" "eo_artifacts" {
  bucket                  = aws_s3_bucket.eo_artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "eo_artifacts" {
  bucket = aws_s3_bucket.eo_artifacts.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "eo_artifacts" {
  bucket = aws_s3_bucket.eo_artifacts.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Required for HTTP Range requests from TiTiler / MapLibre / QGIS /vsicurl/
resource "aws_s3_bucket_cors_configuration" "eo_artifacts" {
  bucket = aws_s3_bucket.eo_artifacts.id

  cors_rule {
    allowed_headers = ["Range", "If-None-Match", "Origin"]
    allowed_methods = ["GET", "HEAD"]
    allowed_origins = var.allowed_cors_origins
    expose_headers  = ["ETag", "Content-Length", "Content-Range", "Accept-Ranges"]
    max_age_seconds = 3600
  }
}

# Transition older intermediate COGs to Intelligent-Tiering while keeping recent Zarr chunks hot
resource "aws_s3_bucket_lifecycle_configuration" "eo_artifacts" {
  bucket = aws_s3_bucket.eo_artifacts.id

  rule {
    id     = "archive-cold-cogs"
    status = "Enabled"

    filter {
      prefix = "cogs/"
    }

    transition {
      days          = 90
      storage_class = "INTELLIGENT_TIERING"
    }
  }
}

data "aws_iam_policy_document" "eo_rw" {
  statement {
    sid    = "ListEoPrefixes"
    effect = "Allow"
    actions = [
      "s3:ListBucket",
      "s3:GetBucketLocation",
    ]
    resources = [aws_s3_bucket.eo_artifacts.arn]
  }

  statement {
    sid    = "ReadWriteCogsAndZarr"
    effect = "Allow"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
    ]
    resources = [
      "${aws_s3_bucket.eo_artifacts.arn}/cogs/*",
      "${aws_s3_bucket.eo_artifacts.arn}/zarr/*",
    ]
  }
}

resource "aws_iam_policy" "eo_rw" {
  name        = "${var.bucket_name}-rw-policy"
  description = "Least-privilege read/write access to COG and Zarr prefixes for eo-cloud-atlas."
  policy      = data.aws_iam_policy_document.eo_rw.json
}
