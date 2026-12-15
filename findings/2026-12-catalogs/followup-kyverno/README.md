# Follow-up: kyverno-mcp tool hints

Date: 2026-12-14.

The catalog run flagged `list_contexts` in the `kyverno` entry (HINT003). Reading the server's source showed the cause: none of its five tools set behaviour hints, so the server publishes its library's defaults for all of them (`readOnlyHint=false`, `destructiveHint=true`, `idempotentHint=false`, `openWorldHint=true`). `declperm` reported one of the five because `HINT003` only matches read-style name prefixes. `help` and `show_violations` are read-only too and were not flagged.

A fix was proposed upstream in [nirmata/kyverno-mcp#94](https://github.com/nirmata/kyverno-mcp/pull/94). It is open and not merged as of this date.

## Files

| File | What it is |
|---|---|
| `before-tools.json` | `tools/list` response from a build of upstream `main` at `9062fe7` |
| `after-tools.json` | `tools/list` response from a build of the proposed change at `b4d33dc` |

Both were captured over stdio from a locally built binary, with no cluster attached.

## Result

```text
$ declperm audit before-tools.json --fail-on none
review HINT003 tools-list/before-tools :: list_contexts - Read-style tool name, but declared destructive and not read-only: readOnlyHint=false, destructiveHint=true
1 finding(s): 0 error, 1 review

$ declperm audit after-tools.json --fail-on none
0 finding(s): 0 error, 0 review
```
