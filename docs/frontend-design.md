# Frontend design

KernelScope tells you what is wrong with a process and how sure it is. The interface
is built around that second part.

## The one rule: solid is measured, dashed is suspected

- A finding that is confirmed (measured, or proven from two sources) has a solid left edge
  and a solid underline under the word "Confirmed".
- A finding that is only suspected has a dashed left edge and a dashed underline.
- On the timeline, a confirmed finding is shaded with a solid outline and a suspected one
  with a dashed outline.
- In the wait-for graph, the deadlock cycle is solid red when confirmed and dashed red
  when only suspected.
- Severity (critical, high, medium, low) is written as a word and also shown by the edge
  thickness, so nothing depends on colour alone.

## Layout

- Left rail: the process list with search, a Mine / All switch, a switch for hiding kernel
  threads, and sortable columns. Kernel threads have no virtual memory, which is how they
  are told apart.
- Right side: a header for the selected process with its live numbers, underline tabs, and
  the tab content. On the Investigation tab the findings come first and the timeline second.
- Below 900 px the rail sits above the workspace and the tabs scroll sideways.

## Tokens (src/index.css)

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| ink | #1b2330 | #e6e9ef | text |
| ink-2 | #566074 | #a3adbd | secondary text |
| paper | #f6f7f9 | #10141a | page |
| panel | #ffffff | #171c24 | rail, run bar, finding cards |
| rule | #d5dae1 | #29313d | hairlines |
| accent | #2f5fd0 | #7ea2ff | selection, primary action, CPU line |
| crit / high / med / low | #b3261e / #c2410c / #a8660a / #4f6079 | lighter | severity |
| ok | #2e7d5b | #5cc29a | healthy |

The theme follows the system setting. Charts read the same tokens (src/charts/theme.ts),
so they switch with the page.

Type is Source Sans 3, installed from npm so it works offline, with tabular numerals so
PIDs and counts line up.

## Where things live

- src/charts/Chart.tsx wraps ECharts once: init, resize, theme change.
- src/charts/theme.ts holds the colour and axis helpers.
- src/charts/CombinedTimeline.tsx draws the stacked timeline and the finding bands.
- src/components/FindingsList.tsx draws one finding: severity, confidence, evidence,
  next steps and the graph.
- src/pages/Explorer.tsx polls the process list once and feeds both the rail and the header.
