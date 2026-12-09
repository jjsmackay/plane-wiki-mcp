# server-bootstrap Specification

## Purpose

Defines how clients reach and authenticate to the Plane wiki MCP server, and the diagnostic tools that confirm a working connection.

## Requirements

### Requirement: OAuth HTTP endpoint
The server SHALL serve an MCP endpoint at `<prefix>/http/mcp` that authenticates callers through Plane OAuth and publishes the OAuth discovery metadata MCP clients need to start that flow.

#### Scenario: Unauthenticated request is challenged
- **WHEN** a client sends an MCP request to `/http/mcp` without a bearer token
- **THEN** the server responds 401 and points the client at its OAuth protected-resource metadata

#### Scenario: Discovery metadata is published
- **WHEN** a client fetches the OAuth protected-resource metadata for `/http/mcp`
- **THEN** the response names this server's own URL as the resource and its authorization server

### Requirement: API key HTTP endpoint
The server SHALL serve an MCP endpoint at `<prefix>/http/api-key/mcp` that authenticates each request with a Plane API key and workspace slug supplied in request headers.

#### Scenario: Missing API key is rejected
- **WHEN** a client calls `/http/api-key/mcp` without an API key header
- **THEN** the server rejects the request with 401 before any tool runs

### Requirement: Path prefix
The server SHALL mount every route under the value of `MCP_PATH_PREFIX` when it is set, so it can share a hostname with other services behind a reverse proxy.

#### Scenario: Prefixed deployment
- **WHEN** `MCP_PATH_PREFIX` is `/plane-wiki`
- **THEN** the OAuth endpoint is served at `/plane-wiki/http/mcp` and the API key endpoint at `/plane-wiki/http/api-key/mcp`

### Requirement: Local stdio mode
The server SHALL run over stdio when started in `stdio` mode, authenticating with `PLANE_API_KEY` and `PLANE_WORKSPACE_SLUG` from the environment, and SHALL refuse to start in that mode when either is missing.

#### Scenario: Missing credentials in stdio mode
- **WHEN** the server is started in `stdio` mode without `PLANE_API_KEY`
- **THEN** it exits with an error naming the missing variable

### Requirement: HTTP configuration check
The server SHALL refuse to start in `http` mode unless the OAuth base URL, client id, client secret and JWT signing key are set, naming each missing variable.

#### Scenario: Missing signing key
- **WHEN** the server is started in `http` mode without `PLANE_OAUTH_PROVIDER_JWT_SIGNING_KEY`
- **THEN** it exits with an error naming that variable

### Requirement: Tool arguments are not logged by default
The server SHALL leave tool arguments out of its logs unless `LOG_PAYLOADS=true`, because page tools carry whole page bodies.

#### Scenario: Default logging
- **WHEN** a tool is called and `LOG_PAYLOADS` is unset
- **THEN** the log line records the tool name and outcome but not its arguments

### Requirement: Ping tool
The server SHALL expose a `ping` tool that returns the server name and version without calling Plane.

#### Scenario: Ping
- **WHEN** an authenticated client calls `ping`
- **THEN** it receives the server name and installed version

### Requirement: Whoami tool
The server SHALL expose a `whoami` tool that returns the authenticated Plane user's id and display name and the workspace the connection is bound to.

#### Scenario: Whoami over OAuth
- **WHEN** a client authenticated through OAuth calls `whoami`
- **THEN** it receives its Plane user id, display name and workspace slug

#### Scenario: Plane rejects the credentials
- **WHEN** Plane returns an error for the user lookup
- **THEN** the tool fails with a message carrying Plane's status code
