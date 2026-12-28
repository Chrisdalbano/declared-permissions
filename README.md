# declperm

Checks what AI-agent tool integrations **declare** about their own permissions.

When a team connects an agent to a tool server, two declarations are usually all it can see before running anything:

1. the **network confinement** written in the catalog entry it installs from (which hosts the server may reach), and
2. the **behaviour hints** published with each tool (read-only, destructive, idempotent, open-world).

`declperm` reads those declarations and reports the ones that are unrestricted, missing or self-contradictory. It does not run the server and does not read its source. It answers a narrower question: is the declaration itself usable?

## Try it on your server

You need Python 3.10+ and Node. The first command asks your server for its tool list with the official MCP Inspector; replace the part after `--cli` with the command that starts your server.

```sh
npx -y @modelcontextprotocol/inspector --cli npx -y @modelcontextprotocol/server-filesystem /tmp --method tools/list > tools.json
pip install declperm
declperm audit tools.json
```

The filesystem server in this example comes back with `0 finding(s)`: all 14 of its tools publish hints. Commit `tools.json` and the [CI check](#check-for-wider-permissions-in-ci) will tell you when a later version declares something wider.

## What it reads


| Input | File | What is checked |
|---|---|---|
| ToolHive catalog entry | `server.json` | network profile, tool hints |
| Docker MCP catalog entry | `server.yaml` | `allowHosts`, `disableNetwork`, `volumes` |
| Any tools list | `{"tools": [...]}`, a bare list, or a raw `tools/list` response | tool hints |

The tools-list input is the protocol-neutral path. Anything that can print its tools and their hints as JSON can be checked.

## Install

```sh
pip install declperm
# Docker catalog files are YAML and need PyYAML:
pip install "declperm[yaml]"
```

Python 3.10 or newer. No required dependencies.

## Use

```sh
declperm audit path/to/server.json          # one entry
declperm audit registries/toolhive/servers  # a whole catalog folder
declperm audit tools.json --format sarif    # for code-scanning upload
declperm stats registries/toolhive/servers  # counts only
declperm diff old/server.json server.json   # what got wider since last time
```

Example output:

```text
error  HINT002 toolhive/terraform :: list_workspace_policy_sets - Tool is declared both read-only and destructive: readOnlyHint and destructiveHint are both true
review HINT003 toolhive/terraform :: list_workspace_variables - Read-style tool name, but declared destructive and not read-only: readOnlyHint=false, destructiveHint=true
error  NET001 toolhive/fetch - Outbound network access is declared as unrestricted: insecure_allow_all is true
```

Exit code is `1` when an `error` finding exists, `0` otherwise, and `2` when nothing could be read. Use `--fail-on review` to fail on any finding, or `--fail-on none` to only report. `--rule ID` limits the report to one rule and can be repeated.

## Check for wider permissions in CI

`declperm diff OLD NEW` compares two versions of the same file or folder. It exits with `1` when something got wider: a host or volume was added, the network was opened, a hint became less safe, a new tool is not declared read-only, or an existing tool accepts more than it did. A hint that is left out counts as the MCP default, so deleting hints is also reported. Exit code `2` means a file could not be read.

### Tool inputs

A tool can keep its name and its hints and still start accepting a new argument. `diff` compares the published input schemas and puts each change in one of three groups:

| Group | Examples | Fails the check |
|---|---|---|
| `wider` | new argument, more types or values allowed, a limit raised or removed, unlisted arguments now accepted | yes |
| `narrower` | argument removed, limit added, argument now required | no |
| `review` | description changed, argument no longer required, pattern changed, or a change it cannot rank | no |

Input comparison is new in 0.3.0. Until that version is on PyPI, install it with `pip install git+https://github.com/Chrisdalbano/declared-permissions`.

### GitHub Action

For a repository that keeps its catalog entry or a saved `tools/list` response under version control:

```yaml
on: pull_request
permissions:
  contents: read
jobs:
  permissions:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
        with:
          fetch-depth: 0
      - uses: Chrisdalbano/declared-permissions@v0.2.1
        with:
          path: tools.json
          base-ref: ${{ github.event.pull_request.base.sha }}
```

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
- Input comparison covers the common parts of JSON Schema. Rules it does not know are reported as `review` when they change.
- Remote (hosted) entries are not checked for network confinement, because a catalog cannot confine a server it does not run.

## What it found

`findings/2026-12-catalogs/` is a dated run over two public catalogs, with the data files and the exact commits used.

`findings/2026-12-drift/` follows one of those catalogs over six months. Between September and December 2026, 16 of the 88 entries present in both snapshots declared something wider than before.

`findings/2026-12-inputs/` repeats that comparison with tool inputs included: 22 of the 88 entries, and 58 existing tools that accept more than they did.

## Develop

```sh
pip install PyYAML   # the Docker catalog tests read YAML
python -m unittest discover -s tests -v
```

Found a wrong result, or a catalog format it should read? [Open an issue](https://github.com/Chrisdalbano/declared-permissions/issues).

## License

Apache-2.0.
