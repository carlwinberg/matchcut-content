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

# The pack-publish identity is now the dedicated scaleway_iam_application.publisher
# (matchcut-pack-publisher, iam.tf / MCG-85), referenced directly in the bucket
# policy — no longer the org-admin matchcut-terraform application.
