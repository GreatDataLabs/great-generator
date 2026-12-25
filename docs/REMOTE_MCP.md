# Remote MCP (Streamable HTTP)

Great Generator keeps local stdio MCP as the default and adds an explicitly
configured Streamable HTTP mode for controlled deployments.

```bash
pip install "great-generator[mcp-remote]"
```

Remote MCP requires Python 3.11 or later because the current MCP Python SDK v2
does. The base Great Generator package continues to support Python 3.9+.

## Local development

Unauthenticated HTTP is rejected unless it is explicitly enabled on a loopback
interface:

```bash
great-generator-mcp \
  --transport streamable-http \
  --host 127.0.0.1 \
  --port 8000 \
  --dev-unauthenticated
```

Endpoint: `http://127.0.0.1:8000/mcp`

Never expose this development mode through a tunnel or public ingress.

## Authenticated deployment

Great Generator acts only as an OAuth resource server. Use Auth0, Microsoft
Entra ID, Okta, Keycloak or another standards-compliant authorization server to
issue access tokens.

```bash
export GREAT_GENERATOR_MCP_HOST=0.0.0.0
export GREAT_GENERATOR_MCP_PORT=8000
export GREAT_GENERATOR_MCP_PATH=/mcp
export GREAT_GENERATOR_MCP_PUBLIC_URL=https://mcp.example.com/mcp
export GREAT_GENERATOR_MCP_ALLOWED_HOSTS=mcp.example.com,mcp.example.com:443
export GREAT_GENERATOR_MCP_ALLOWED_ORIGINS=https://mcp.example.com
export GREAT_GENERATOR_MCP_OAUTH_ISSUER=https://idp.example.com/
export GREAT_GENERATOR_MCP_OAUTH_AUDIENCE=https://mcp.example.com/mcp
export GREAT_GENERATOR_MCP_OAUTH_JWKS_URL=https://idp.example.com/.well-known/jwks.json

great-generator-mcp --transport streamable-http
```

The verifier checks JWT signature, allowed asymmetric algorithm, issuer, audience,
expiration and subject. The server does not issue tokens and does not accept token
passthrough as authorization.

For this initial remote profile, `GREAT_GENERATOR_MCP_OAUTH_AUDIENCE` must exactly
match `GREAT_GENERATOR_MCP_PUBLIC_URL`. This keeps the SDK's resource binding and
the JWT audience check aligned rather than accepting a token minted for another
API.

Host and Origin checks are always enabled. If the allowlists are omitted, Great
Generator derives a conservative exact hostname and origin from `PUBLIC_URL`.
Set the values explicitly when a trusted browser origin differs from the MCP
resource origin. Do not use unrestricted wildcard hostnames.

## Tool scopes

| Tool | Required scope |
|---|---|
| `parse_ddl` | `schema:read` |
| `generate_from_schema` | `generate:execute` |
| `generate_relational` | `generate:execute` |
| `validate_query_coverage` | `validate:execute` |
| `export_dataset` | `artifact:write` |
| `generate_mongodb_documents` | `generate:execute` |
| `generate_cassandra_data` | `generate:execute` |
| `generate_property_graph` | `generate:execute` |
| `generate_multimodel_dataset` | `generate:execute` |

The local and remote transports use the same registry and handlers. Optional tools
are not advertised unless their implementation is registered.

The multi-model tools generate local artifacts under the configured allowed
root. They do not accept database connection strings and do not perform remote
database writes.

## Current gate

The transport and security configuration are implemented, but public deployment
must wait for a real identity-provider integration test, MCP protocol conformance
test, tenant-aware artifact storage, quotas and a bounded worker. Large datasets
should continue to use local/Spark workflows rather than HTTP responses.
