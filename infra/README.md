# Match Cut infra — pack delivery

Terraform for the **pack-delivery object storage bucket** (MCG-31): a public-read
Scaleway Object Storage bucket that statically serves the built packs +
`manifest.json`. No server — distinct from the authenticated score API.

## Where it lives

- **Scaleway org:** the shared Swordstream org (same account as SpectraQC).
- **Scaleway project:** **MatchCut** (`75af3548-f2d7-4a8b-a15c-357959a54360`) — a
  **separate project** from SpectraQC (`16e0dc56-…`). Never target SpectraQC's project.
- **Region:** `fr-par` (EU).

## Credentials (never committed)

Use a **MatchCut-scoped** Scaleway API key (IAM application limited to the MatchCut
project), exported as env vars:

```sh
export SCW_ACCESS_KEY=...        # MatchCut-scoped API key
export SCW_SECRET_KEY=...
```

`project_id` and `region` default to the MatchCut values in `variables.tf`.

## Apply

```sh
cd infra
terraform init
terraform plan      # review
terraform apply
terraform output bucket_endpoint   # base URL the client polls
```

State is local for now (gitignored); a remote state bucket is a follow-up. Pack
publishing into this bucket from CI is MCG-32.
