# Match Cut — dedicated publish-only identity for the pack bucket (MCG-85).
#
# Before MCG-85 the pack-publish pipeline authenticated as `matchcut-terraform` —
# the same org-admin-scoped application that provisions all MatchCut infra and (pre
# MCG-76) connected to the score DB. So the content-repo publish secrets were an
# admin-equivalent key for the whole project. This splits out a dedicated service
# account whose ONLY permission is Object Storage — shrinking the blast radius of a
# leaked publish credential to the pack bucket alone.
#
# IAM caveat (same as MatchCut/infra/iam.tf, MCG-76): the matchcut-terraform deploy
# identity can create applications + API keys but NOT IAM policies, so the policy
# below must be created once by an IAM-capable admin identity and imported (or this
# config applied with admin creds). The API key is minted out-of-band and set as the
# content-repo publish secret (SCW_ACCESS_KEY/SCW_SECRET_KEY).

resource "scaleway_iam_application" "publisher" {
  name        = "matchcut-pack-publisher"
  description = "Publish-only service account for the matchcut-packs bucket (MCG-85)"
}

resource "scaleway_iam_policy" "publisher_objectstorage" {
  name           = "matchcut-pack-publisher-objectstorage"
  description    = "Object Storage on the MatchCut project — scoped to the matchcut-packs bucket by the authoritative bucket policy (MCG-85)"
  application_id = scaleway_iam_application.publisher.id

  rule {
    project_ids          = [var.project_id]
    permission_set_names = ["ObjectStorageFullAccess"]
  }
}

output "publisher_application_id" {
  description = "Id of the matchcut-pack-publisher IAM application (MCG-85) — mint the publish key against THIS application, not matchcut-terraform."
  value       = scaleway_iam_application.publisher.id
}
