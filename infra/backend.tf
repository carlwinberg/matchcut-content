# Remote Terraform state on Scaleway Object Storage (S3-compatible), fr-par/EU.
# Shares the `matchcut-tfstate` bucket with MatchCut/infra but under a distinct key
# (the two states never mix). Credentials are env-supplied (AWS_ACCESS_KEY_ID /
# AWS_SECRET_ACCESS_KEY = a matchcut-terraform key); never committed.
terraform {
  backend "s3" {
    bucket                      = "matchcut-tfstate"
    key                         = "matchcut/content-infra/terraform.tfstate"
    region                      = "fr-par"
    endpoints                   = { s3 = "https://s3.fr-par.scw.cloud" }
    skip_credentials_validation = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    skip_metadata_api_check     = true
    skip_s3_checksum            = true
  }
}
