# Match Cut — pack-delivery object storage (MCG-31).
#
# A public-read Scaleway Object Storage bucket that statically serves the built
# packs + manifest.json (no server). Lives in the MatchCut Scaleway PROJECT,
# inside the shared Swordstream org (decision "option B", 2026-06-08) — never the
# SpectraQC project. Credentials come from the environment, never the repo:
#   SCW_ACCESS_KEY, SCW_SECRET_KEY  (a MatchCut-scoped API key)

terraform {
  required_version = ">= 1.5"
  required_providers {
    scaleway = {
      source  = "scaleway/scaleway"
      version = "~> 2.0"
    }
  }
  # State is local for now (gitignored); a remote state bucket is a follow-up.
}

provider "scaleway" {
  region     = var.region
  project_id = var.project_id
  # access_key / secret_key from SCW_ACCESS_KEY / SCW_SECRET_KEY env vars.
}

resource "scaleway_object_bucket" "packs" {
  name       = var.bucket_name
  region     = var.region
  project_id = var.project_id

  tags = {
    product = "matchcut"
    purpose = "pack-delivery"
  }
}

# Public read of objects only (static pack/manifest delivery). No listing, no write.
resource "scaleway_object_bucket_policy" "packs_public_read" {
  bucket     = scaleway_object_bucket.packs.id
  project_id = var.project_id

  policy = jsonencode({
    Version = "2023-04-17"
    Statement = [
      {
        Sid       = "PublicReadObjects"
        Effect    = "Allow"
        Principal = "*"
        Action    = ["s3:GetObject"]
        Resource  = ["${var.bucket_name}/*"]
      }
    ]
  })
}

output "bucket_endpoint" {
  description = "Base URL the client polls; manifest at <endpoint>/manifest.json"
  value       = "https://${var.bucket_name}.s3.${var.region}.scw.cloud"
}
