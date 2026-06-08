variable "project_id" {
  description = "Scaleway MatchCut project id (NOT SpectraQC, which is 16e0dc56-...)."
  type        = string
  default     = "75af3548-f2d7-4a8b-a15c-357959a54360"
}

variable "region" {
  description = "Scaleway region (EU). fr-par / nl-ams / pl-waw are all EU."
  type        = string
  default     = "fr-par"
}

variable "bucket_name" {
  description = "Globally-unique object bucket name for pack delivery."
  type        = string
  default     = "matchcut-packs"
}

variable "uploader_application_id" {
  description = "IAM application that publishes packs (terraform + CI). Granted full access in the bucket policy so the authoritative policy doesn't lock it out."
  type        = string
  default     = "02b3a7da-50b2-4887-bdcf-dafb289aab85" # matchcut-terraform
}
