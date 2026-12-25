# Kubernetes deployment note

Use the sample manifests only after replacing placeholder issuer/audience/JWKS
values and providing TLS ingress. Apply NetworkPolicy, Pod Security Standards,
resource limits, a read-only root filesystem and an authorized artifact backend.
The manifests are an operator starting point, not a production-tested claim.
