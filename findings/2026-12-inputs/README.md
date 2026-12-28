# Tools that kept their name and started accepting more

Date: 2026-12-28. Tool: `declperm diff` 0.3.0, which compares tool inputs.

This is a second pass over the three ToolHive catalog snapshots in [`2026-12-drift`](../2026-12-drift/). The first pass compared hosts, volumes and behaviour hints. It said nothing when a tool kept its name and its hints and began to accept a new input. This pass does.

## Result

| | June to September | September to December |
|---|---|---|
| Entries in both snapshots | 108 | 88 |
| Entries wider, first pass (hosts, volumes, hints, new tools) | 22 | 16 |
| Entries wider, with inputs included | 30 | 22 |
| Tools present on both sides | 920 | 808 |
| Of those, tools with at least one wider input | 149 (in 18 entries) | 58 (in 16 entries) |
| New inputs added to existing tools | 253 | 108 |
| Tools whose own description changed | 106 | 162 |

Leaving inputs out missed 8 entries in the first period and 6 in the second.

## What this does not show

- Most new inputs look ordinary: a filter, a page number, an analytics field. Wider means the tool accepts something it did not accept before. It does not mean the change is risky, and nobody has labelled these changes by hand yet.
- A few servers account for much of the count. In the first period `pagerduty` and `buildkite` make up 142 of the 306 wider input changes.
- A changed description is listed for review and is never counted as wider.
- This is one catalog, and it says nothing about what the servers do at run time.

For a much larger measurement of the same kind of change, see [The Name Is Not the Tool](https://arxiv.org/abs/2612.25397) (Meta, December 2026).

## Reproduce

Export the snapshots as described in [`2026-12-drift`](../2026-12-drift/README.md#reproduce), then:

```sh
declperm diff ../7fdf48f ../772a8cc --format json --fail-on none
declperm diff ../772a8cc ../c53c2ae --format json --fail-on none
```

The first pass was made with 0.2.0, which does not compare inputs.
