# How declared permissions changed in one MCP catalog over six months

Snapshot date: 2026-12-16. Tool: `declperm diff`, added after 0.1.0.

This compares three snapshots of the public [ToolHive catalog](https://github.com/stacklok/toolhive-catalog) (`registries/toolhive/servers`). It reads the published files only. No server was run.

| Snapshot | Commit | Entries |
|---|---|---|
| 2026-06-14 | `7fdf48f8659a904a98e7c28741a13443eaaf88b3` | 110 |
| 2026-09-14 | `772a8ccb958f55b773b87c8feb5aa71d5b68c9d7` | 111 |
| 2026-12-14 | `c53c2ae072748fe59c8dc2103458a84fdfd0ba37` | 108 |

## Result

| | June to September | September to December |
|---|---|---|
| Entries in both snapshots | 108 | 88 |
| Entries with at least one wider declaration | 22 | 16 |
| Network hosts added | 11 (in 9 entries) | 8 (in 5 entries) |
| Network opened completely | 0 | 1 (`everything`) |
| Existing tools whose hints became less safe | 4 (in 2 entries) | 4 (in 1 entry) |
| New tools not declared read-only | 66 (in 15 entries) | 85 (in 13 entries) |
| New tools declared read-only | 70 | 149 |

Tool changes can only be seen where both snapshots carry tool definitions: 54 entries in the first period and 46 in the second.

Most of the widening comes from new tools, so a review done when a server was installed would not have covered them.

## What this does not show

- Wider is not the same as wrong. A new host can fix a broken feature, and a hint that moves from non-destructive to destructive can be a correction.
- `everything` is a reference server for testing clients.
- A new tool with no read-only hint counts as "not declared read-only", because that is the protocol's default. That covers 28 of the 66 tools in the first period and 10 of the 85 in the second.
- This is one catalog. It says nothing about what the servers do at run time.

## Reproduce

```sh
git clone https://github.com/stacklok/toolhive-catalog
cd toolhive-catalog
for c in 7fdf48f 772a8cc c53c2ae; do
  mkdir -p ../$c && git archive $c registries/toolhive/servers | tar -x -C ../$c
done
declperm diff ../7fdf48f ../772a8cc --fail-on none
declperm diff ../772a8cc ../c53c2ae --fail-on none
```

The full lists of changes are in the two JSON files next to this one.
