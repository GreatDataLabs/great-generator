# Remote MCP deployment

The checked-in container is a reproducible **development and security-integration
baseline**. It is not evidence that every cloud target is production tested.

```bash
cd deploy/mcp_remote
docker compose up --build
```

The compose profile binds to loopback and requires explicit development mode. For
an authenticated environment, copy `.env.example`, configure an external OAuth
provider and place the container behind HTTPS ingress.

Deployment notes are provided for Azure Container Apps, AWS ECS, GCP Cloud Run and
Kubernetes. Only the generic container build is implemented in this phase; provider
templates must be verified in the target account before being described as tested.

## Operational requirements

- run as a non-root user;
- mount a bounded writable artifact volume; keep the root filesystem read-only;
- set CPU/memory/pid limits;
- terminate TLS at a trusted ingress;
- do not bake credentials into the image;
- configure health checks separately from `/mcp`;
- use an external job queue for large generation;
- set artifact expiration and cleanup policies;
- block arbitrary database connection strings.
