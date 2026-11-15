# Board reference

- Owner: `MartinMcCurley` (user)
- Project number: `3`
- URL: https://github.com/users/MartinMcCurley/projects/3
- Node ID observed 15 November 2026: `PVT_kwHOBNO-M84Brwj-`
- Latest setup verification: private, open, title `@MartinMcCurley's RoseBot`, four backlog issues.
- The board changed while setup was running. Always refresh rather than relying on these counts.

These observations are a lookup aid; refresh live metadata before mutations.

| Field | Type / options observed |
|---|---|
| Status | Backlog, Ready, In progress, In review, Done |
| Priority | P0, P1, P2 |
| Size | XS, S, M, L, XL |
| Estimate | Number |
| Start date | Date |
| Target date | Date |

Title, Assignees, Labels, Linked pull requests, Milestone, Repository, Reviewers,
Parent issue, Sub-issues progress, Created, Updated and Closed are also present.
They are content/derived fields rather than freely editable custom fields.

Read-only inspection:

```powershell
gh project view 3 --owner MartinMcCurley --format json
gh project field-list 3 --owner MartinMcCurley --format json
gh project item-list 3 --owner MartinMcCurley --limit 200 --format json
```

Compare `items.length` with `totalCount`; raise the limit or paginate GraphQL if
necessary. For richer schema or unsupported operations, use Projects v2 GraphQL
and inspect the current `dataType` before choosing a value input. The helper
queries field data types for editable scalar fields.

For an authorized single-select update, `gh project item-edit` needs the project
node ID, project-item node ID, field ID and option ID. Use `--date YYYY-MM-DD` for
date fields, `--number` for estimates, and `--clear` to remove a value. The helper
resolves and verifies these inputs; avoid copying old IDs into commands.

This board skill does not automatically publish comments, create tasks or move
work to Done when another skill is invoked.
