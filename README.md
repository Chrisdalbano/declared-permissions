# declperm

Checks what AI-agent tool integrations **declare** about their own permissions.

When a team connects an agent to a tool server, two declarations are usually all it can see before running anything:

1. the **network confinement** written in the catalog entry it installs from (which hosts the server may reach), and
2. the **behaviour hints** published with each tool (read-only, destructive, idempotent, open-world).

`declperm` reads those declarations and reports the ones that are unrestricted, missing or self-contradictory. It does not run the server and does not read its source. It answers a narrower question: is the declaration itself usable?

It currently reads:

| Input | File | What is checked |
|---|---|---|
| ToolHive catalog entry | `server.json` | network profile, tool hints |
| Docker MCP catalog entry | `server.yaml` | `allowHosts`, `disableNetwork`, `volumes` |
| Any tools list | `{"tools": [...]}`, a bare list, or a raw `tools/list` response | tool hints |

The tools-list input is the protocol-neutral path. Anything that can print its tools and their hints as JSON can be checked.

## Install

```sh
pip install "git+https://github.com/Chrisdalbano/declared-permissions"
# Docker catalog files are YAML and need PyYAML:
pip install "declperm[yaml] @ git+https://github.com/Chrisdalbano/declared-permissions"
```

Python 3.10 or newer. No required dependencies.

## Use

```sh
declperm audit path/to/server.json          # one entry
declperm audit registries/toolhive/servers  # a whole catalog folder
declperm audit tools.json --format sarif    # for code-scanning upload
declperm stats registries/toolhive/servers  # counts only
```

Example output:

```text
error  HINT002 toolhive/terraform :: list_workspace_policy_sets - Tool is declared both read-only and destructive: readOnlyHint and destructiveHint are both true
review HINT003 toolhive/terraform :: list_workspace_variables - Read-style tool name, but declared destructive and not read-only: readOnlyHint=false, destructiveHint=true
error  NET001 toolhive/fetch - Outbound network access is declared as unrestricted: insecure_allow_all is true
```

Exit code is `1` when an `error` finding exists, `0` otherwise, and `2` when nothing could be read. Use `--fail-on review` to fail on any finding, or `--fail-on none` to only report. `--rule ID` limits the report to one rule and can be repeated.

## Rules

| ID | Severity | Meaning |
|---|---|---|
| `NET001` | error | A locally run server declares unrestricted outbound network access. |
| `NET002` | review | A locally run server declares no network confinement at all. |
| `HINT001` | review | A tool publishes no behaviour hints. |
| `HINT002` | error | A tool is declared both read-only and destructive. |
| `HINT003` | review | The tool name starts with `list`, `get`, `read`, `search` or `describe`, but it is declared destructive and not read-only. |
| `HINT004` | review | The tool name starts with `delete`, `remove`, `drop`, `destroy` or `purge`, but it is declared read-only or non-destructive. |

`error` means the declaration is unrestricted or contradicts itself, which can be seen without knowing what the tool does. `review` means a person has to look: a name can mislead, and an unrestricted network profile is sometimes correct (a general fetch server needs it).

## Limits

- It checks declarations only. A tool that is honestly labelled destructive passes. A tool that lies consistently also passes. Comparing hints with the handler's source is a different job; see `LANDSCAPE.md` for tools that attempt it.
- `HINT003` and `HINT004` match name prefixes. They are conservative on purpose and will miss tools with unusual names.
- `NET001` does not judge whether unrestricted access is justified.
- Remote (hosted) entries are not checked for network confinement, because a catalog cannot confine a server it does not run.

## What it found

`findings/2026-12-catalogs/` is a dated run over two public catalogs, with the data files and the exact commits used.

## Develop

```sh
pip install PyYAML   # the Docker catalog tests read YAML
python -m unittest discover -s tests -v
```

## License

Apache-2.0.
