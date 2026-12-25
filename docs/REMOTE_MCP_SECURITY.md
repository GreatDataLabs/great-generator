# Remote MCP security model

## Secure defaults

- Stdio remains the default transport.
- Remote mode fails closed without OAuth issuer, audience and JWKS configuration.
- Unauthenticated HTTP is accepted only when explicitly enabled on loopback.
- Non-loopback configuration requires an HTTPS public URL.
- MCP transport Host and Origin checks are enabled with exact allowlists derived
  from the public URL or supplied by the operator.
- JWT verification accepts configured asymmetric algorithms and validates signature,
  issuer, audience, expiration and subject.
- Each tool has a distinct authorization scope.
- Existing row limits, allowed-root checks, overwrite protection and preview limits
  remain active.
- Token material is never logged.
- The service never executes shell commands or user-provided Python.

```mermaid
sequenceDiagram
    participant C as MCP client
    participant I as External OAuth provider
    participant R as Great Generator resource server
    participant T as Bounded tool handler
    C->>I: OAuth flow / client credentials
    I-->>C: Signed access token
    C->>R: Streamable HTTP + bearer token
    R->>I: Fetch/cache JWKS as needed
    R->>R: Verify signature, issuer, audience, exp
    R->>R: Enforce tool scope
    R->>T: Validated bounded arguments
    T-->>R: Summary / artifact reference
    R-->>C: Structured MCP response
```

## Threat boundaries

| Threat | Control |
|---|---|
| Path traversal | Resolved paths must remain beneath the configured allowed root. |
| Unbounded generation | Soft/hard row limits and request-body/session limits. |
| Unauthorized tool use | OAuth authentication plus tool-specific scopes. |
| Weak token binding | Issuer and audience/resource validation. |
| Credential leakage | Tokens are not persisted or logged; exceptions return no token material. |
| Database destruction | Remote database writes are not registered; local MongoDB helper is insert-only and explicit. |
| Cross-tenant artifact access | Not yet implemented; therefore public multi-tenant deployment is blocked. |
| SSRF | Tool inputs do not accept arbitrary URLs; JWKS URL is operator configuration. |
| Prompt injection | Metadata is treated as data; no generated text is evaluated or executed. |

## Production gate

Before internet exposure, verify all of the following:

- real OAuth provider and rotated signing keys;
- HTTPS ingress and strict forwarded-header configuration;
- host/origin checks at the MCP SDK and ingress layers;
- tenant-aware artifact store and authorization tests;
- rate limits, quotas, timeouts and an external worker;
- dependency scanning and container image scanning;
- protocol tests with a supported MCP client;
- audit logging that excludes credentials and sensitive input values.

Remote support pins MCP Python SDK `2.2` or later within the `2.x` line so the
SDK's request-body limits cover Streamable HTTP and OAuth routes and explicit
token-resource validation is available. Keep the SDK, reverse proxy, and
container base image patched as security fixes are released.
