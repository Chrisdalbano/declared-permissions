# Landscape: open tools that check agent-integration permissions

Surveyed 2026-12-13 and 2026-12-14 from each project's repository and README. Star counts and dates are from the GitHub API on those days. "Checks" is what the README says the tool does; none of these tools were run for this survey. Corrections are welcome as issues.

## Scanners

| Project | Licence | Stars | Last push | Works on | Checks |
|---|---|---|---|---|---|
| [snyk/agent-scan](https://github.com/snyk/agent-scan) (formerly Invariant mcp-scan) | Apache-2.0 | 3,340 | 2026-12-11 | client configs, live `tools/list` | tool poisoning, shadowing, toxic flows, secrets |
| [affaan-m/agentshield](https://github.com/affaan-m/agentshield) | MIT | 1,529 | 2026-10-18 | agent config files | secrets, wildcard permissions, risky flags, MCP config risks |
| [cisco-ai-defense/mcp-scanner](https://github.com/cisco-ai-defense/mcp-scanner) | Apache-2.0 | 1,146 | 2026-12-14 | live server, configs, source | YARA and LLM threat analysis, behavioural code scanning |
| [apisec-inc/mcp-audit](https://github.com/apisec-inc/mcp-audit) | MIT | 168 | 2026-08-18 | configs, server source | secrets, shadow APIs, code-level vulnerabilities |
| [nyit-vancouver/mcp-sec-audit](https://github.com/nyit-vancouver/mcp-sec-audit) ([arXiv 2603.21641](https://arxiv.org/abs/2603.21641)) | none stated | 9 | 2026-05-11 | source plus container | file, network and exec reach of server code (AST, taint, eBPF) |
| [saagpatel/MCPAudit](https://github.com/saagpatel/MCPAudit) | MIT | 3 | 2026-12-07 | configs | configured access breadth, instruction-shaped text, schema drift |
| [HailBytes/mcp-security-scanner](https://github.com/HailBytes/mcp-security-scanner) | MIT | 2 | 2026-12-13 | config files | auth, TLS, poisoning, over-privileged tools, broad filesystem roots |

## Tools that look at behaviour hints

| Project | Licence | Stars | Last push | Approach |
|---|---|---|---|---|
| [complira/hintlint](https://github.com/complira/hintlint) | Apache-2.0 | 2 | 2026-09-11 | Static: compares `readOnlyHint`, `destructiveHint` and `openWorldHint` with patterns in TS, JS or Python handler source. Rules `READONLY-001`, `DESTRUCTIVE-001`, `OPEN-WORLD-001`. |
| [anip-protocol/mcp-annotation-check](https://github.com/anip-protocol/mcp-annotation-check) | Apache-2.0 | 0 | 2026-11-28 | Dynamic: calls tools against fixtures and compares the state change with the hints. |

## Where permissions are declared today

- **The protocol itself** has no permission manifest. The 2026-07-28 revision keeps tool annotations as hints and says clients "MUST consider tool annotations to be untrusted unless they come from trusted servers" ([tools page](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)).
- **The MCP registry `server.json`** describes packages, transports, environment variables and arguments. It has no permission fields ([schema](https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/server-json/draft/server.schema.json)).
- **ToolHive** entries carry a network permission profile (`allow_host`, `allow_port`, `insecure_allow_all`) in [stacklok/toolhive-catalog](https://github.com/stacklok/toolhive-catalog). The catalog also ships its own audit skill that checks whether a declared profile still matches the server.
- **Docker's MCP catalog** entries carry `allowHosts`, `disableNetwork` and `volumes` under `run` in [docker/mcp-registry](https://github.com/docker/mcp-registry).

In both catalogs the profile is written by whoever adds the entry. The server does not publish it.

## What this leaves open

1. **Checking the declaration itself.** The scanners above look for malicious or risky content. The two hint tools compare hints with behaviour for three languages or one server. As far as this survey found, none reports plain declaration quality across a catalog: which entries are unrestricted, which tools carry no hints, which hints contradict each other. That is what `declperm` does, and it is deliberately small.
2. **Deriving a permission profile from source and failing CI on drift.** A tool that reads a server's source, proposes the ToolHive or Docker profile, and fails a build when the code starts reaching a host outside the committed profile. `mcp-sec-audit` extracts reach but emits neither format.
3. **Hint checking beyond TS, JS and Python.** Several widely used servers are written in Go.
4. **Scope breadth for hosted servers.** Comparing the OAuth scopes a remote server requests with what its tools need. No README above describes this.

Items 2 to 4 are not built here.
