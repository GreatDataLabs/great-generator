# GCP Cloud Run deployment note

Deploy the generic image with HTTPS, minimum privileges and an external OAuth
issuer whose access tokens match the configured audience. Cloud Run's filesystem
is ephemeral; durable artifacts need an authorized object-store adapter. This
target is a deployment template, not a tested claim.
