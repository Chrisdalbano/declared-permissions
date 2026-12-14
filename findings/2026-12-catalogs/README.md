# What two public MCP catalogs declare about permissions

Snapshot date: 2026-12-14. Tool: `declperm` 0.1.0.

This is a count of declarations, taken from the catalog files as published. No server was run and no server source was read. Every number below can be regenerated with the commands at the end.

## Inputs

| Catalog | Repository | Commit | Entries |
|---|---|---|---|
| ToolHive | [stacklok/toolhive-catalog](https://github.com/stacklok/toolhive-catalog), `registries/toolhive/servers` | `b8e376925317173a58f9fc090a76a29464592462` (2026-12-11) | 108 |
| Docker MCP | [docker/mcp-registry](https://github.com/docker/mcp-registry), `servers` | `7acac061940d9b3d6bbfc7dd26b1e9c2ee17b15c` (2026-11-19) | 327 |

The two catalogs record different things. ToolHive entries carry a network permission profile and, for 62 entries, the tool definitions its CI captured from the server. Docker entries carry run-time confinement fields and no tool definitions.

## 1. Network confinement

Entries that run locally (a container the catalog user starts):

| Declaration | ToolHive (59) | Docker (250) |
|---|---|---|
| Host allowlist | 27 | 3 |
| Network block with no hosts listed | 8 | n/a |
| Network explicitly disabled | n/a | 3 |
| Unrestricted outbound (`insecure_allow_all`) | 23 | n/a |
| Nothing declared | 1 | 244 |

- In the ToolHive catalog, 58 of 59 local entries carry a network profile, and 35 of them restrict it (27 allowlists, 8 with no hosts). 23 open all outbound traffic. Several of those are tools whose job is to reach arbitrary hosts (a fetch server, a browser driver, database clients pointed at a user's own host), which the catalog's own guide lists as the accepted use.
- In the Docker catalog, 6 of 250 local entries declare network confinement: 3 list hosts (`duckduckgo`, `github-official`, `kafka-schema-reg-mcp`) and 3 disable the network (`ast-grep`, `filesystem`, `rust-mcp-filesystem`). The other 244 declare neither field. 25 entries declare volumes. The 250 are 247 `server` entries and 3 `poci` entries; the remaining 77 are `remote`.
- This says what the entries declare. It does not say what either runtime enforces when a field is absent.

Remote entries (49 in ToolHive, 77 in Docker) are left out: a catalog cannot confine a server it does not run.

## 2. Behaviour hints on tools (ToolHive only)

62 entries carry captured tool definitions, 1,164 tools in total. The other 46 entries (37 remote, 9 local) carry none.

| | Tools | Share |
|---|---|---|
| At least one behaviour hint | 889 | 76.4% |
| No behaviour hint | 275 | 23.6% |

By entry: 44 publish hints on every tool, 16 on none, 2 on some.

The 275 unhinted tools sit in 18 entries. A client that follows the protocol's defaults has to treat each of them as not read-only and possibly destructive.

Among the 24 tools whose name starts with `delete`, `remove`, `drop`, `destroy` or `purge`: 20 are declared destructive, 3 publish no hints, and 1 is declared non-destructive.

## 3. Declarations that contradict themselves or their name

Five tools in three servers, out of 889 hinted tools:

| Server | Tool | Declared | Rule |
|---|---|---|---|
| terraform | `list_workspace_policy_sets` | `readOnlyHint=true`, `destructiveHint=true` | HINT002 |
| terraform | `list_workspace_variables` | `readOnlyHint=false`, `destructiveHint=true` | HINT003 |
| terraform | `list_variable_sets` | `readOnlyHint=false`, `destructiveHint=true` | HINT003 |
| kyverno | `list_contexts` | `readOnlyHint=false`, `destructiveHint=true` | HINT003 |
| dolt | `remove_dolt_remote` | `readOnlyHint=false`, `destructiveHint=false` | HINT004 |

The three Terraform rows were traced to the server's source at [hashicorp/terraform-mcp-server](https://github.com/hashicorp/terraform-mcp-server). The catalog pins image `1.4.1`. At the `v1.4.1` tag, the `pkg/tools/tfe` definition of `list_workspace_policy_sets` sets only the read-only hint, and those of the two other tools set no hints, so that SDK's defaults fill in the rest. On `main` at commit `90ec6aa2e64cd70cc1d81b482deb060be8f97fa2`, the default server implementation (`pkg/mcp-official`) declares all three read-only and non-destructive. So this is already corrected upstream and should clear once the catalog pins a newer release; nothing was reported. The kyverno and dolt rows are flagged from the catalog data only and were not checked against source.

HINT003 and HINT004 are name-based and conservative. They are a list for a person to review, not a verdict.

## Limits

- One snapshot of two catalogs. Counts will move as entries change.
- ToolHive's tool definitions are whatever its CI captured for the pinned image, which can lag the server's current source.
- Declared hints are not compared with what a tool does. A consistent but wrong declaration is invisible here.
- "Nothing declared" for Docker entries is a statement about the file, not about the gateway's default behaviour.

## Reproduce

```sh
git clone https://github.com/stacklok/toolhive-catalog && git -C toolhive-catalog checkout b8e376925317173a58f9fc090a76a29464592462
git clone https://github.com/docker/mcp-registry && git -C mcp-registry checkout 7acac061940d9b3d6bbfc7dd26b1e9c2ee17b15c

declperm stats toolhive-catalog/registries/toolhive/servers --format json
declperm stats mcp-registry/servers --format json
declperm audit toolhive-catalog/registries/toolhive/servers --rule HINT002 --rule HINT003 --rule HINT004
```

## Files

- `toolhive-stats.json`, `docker-stats.json`: the counts above.
- `toolhive-entries.csv`, `docker-entries.csv`: one row per entry.
- `toolhive-findings.csv`, `docker-findings.csv`: one row per finding.
