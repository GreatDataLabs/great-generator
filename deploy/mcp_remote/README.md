# Remote MCP container

This image runs Great Generator's Streamable HTTP resource server as a non-root
user. It requires an external OAuth provider; it does not contain an authorization
server.

1. Copy `.env.example` to `.env`.
2. Replace every illustrative URL with your real HTTPS resource and identity
   provider metadata.
3. Place the service behind trusted HTTPS ingress.
4. Run `docker compose up --build`.
5. Verify unauthenticated requests receive `401`, wrong scopes receive `403`, and
   valid scoped requests can call only their allowed tools.

Do not expose `--dev-unauthenticated` outside a process bound to the host loopback
interface. The Compose file intentionally does not enable it.

The artifact volume is the only persistent writable location. Large asynchronous
jobs and multi-tenant artifacts require an external worker/store before public use.
