# Azure Container Apps deployment note

Use the generic container with ingress restricted to HTTPS. Store OAuth/JWKS
configuration as Container Apps secrets or non-secret environment variables as
appropriate. Use managed storage only after tenant-aware artifact authorization is
implemented and tested. This target is a deployment template, not a tested claim.
