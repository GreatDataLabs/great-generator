# AI testing safety scope

The new APIs are local, bounded and data-only. Neither a schema nor a retail
policy contract can register a handler, endpoint, command, or query. JSON
Schema refs and regex patterns are rejected by the fixture subset. Retail mock
tools use only the in-memory synthetic case; money amounts are fictional and
there are no payment, email, database, cloud or model clients in the runtime.

Call arguments cannot set roles or approvals. Invalid arguments are not copied
to logs. Validated names and synthetic arguments are still exported, so do not
provide credentials, personal records or confidential enum values as fixture
inputs. Good fixtures use clearly fictional values.

Input file paths and output folders are explicitly chosen by trusted local
Python callers. Files are not overwritten by default, and artifact file names
are fixed. These helpers are not a sandbox for Python plug-ins or concurrently
mutable filesystem paths. The tests do not certify production data safety.

No new MCP tools, authentication changes, uploads, or live-agent integrations
are enabled. Remote deployment would require a separately tested execution and
ownership boundary. This simulator has no tenant security claims.
