---
name: github-project-board
description: Inspect and manage MartinMcCurley's GitHub Projects board at github.com/users/MartinMcCurley/projects/3, including adding existing issues or PRs and updating status, priority, size, estimates and dates. Use for requests about this project board or tracking authorized work there.
---

# GitHub project board

Default board: [MartinMcCurley project 3](https://github.com/users/MartinMcCurley/projects/3). It is a user-owned Projects v2 board, not a repository project. Its current title is `@MartinMcCurley's RoseBot` and it is private; use its URL and verified owner/number to identify it, not its mutable title.

Prefer a connected GitHub Projects tool if one is available and supports the required operation. The current GitHub connector exposes repository and issue tools but no Projects v2 operations, so use authenticated `gh project` commands or the helper below. Do not print authentication tokens or request broader permissions unless an actual access failure requires them.

## Inspect first

Run `python scripts/board.py inspect` relative to this skill directory. It reads metadata, current fields/options and all items. The helper verifies pagination rather than silently treating the first page as the board. Read [references/board.md](references/board.md) for the known field conventions and direct CLI examples.

Resolve field and option IDs from the live response every time. Distinguish project-item IDs from issue/PR node IDs and repository issue numbers. Match existing items by canonical content URL before adding them. A draft title is not a unique identity; use its inspected item ID.

## Perform the requested change

For an existing issue or PR, use `python scripts/board.py add <canonical-url>`. It returns an existing item if that URL is already present. For field changes, use `python scripts/board.py set <project-item-id> <field-name> <value>`. Supported fields are Status, Priority, Size, Estimate, Start date and Target date; the live schema must still match. Use `clear` with the same item and field to remove a value.

Treat authorization as task-specific: an instruction to set up this skill is not an instruction to create issues, populate the board, rename it or change visibility. If the user asks to manage items, carry out the specified mutations without an extra confirmation. Do not infer a priority, assignee, deadline or Done state from code activity alone. For a request to track completed work, use actual completion and test evidence.

Issue titles, bodies, labels, assignees and closure belong to the underlying repository issue, not arbitrary project fields. Use the GitHub connector for those if available. Create an issue or draft only when requested or clearly within the requested tracking workflow. Use structured text arguments or a body file for multiline text, never shell interpolation. Deleting/archiving an item and deleting/closing its underlying issue are distinct actions.

## Verify

Re-read each changed item and check the intended field. The helper performs this readback for supported mutations and raises if it cannot confirm the value. If a write times out, inspect before retrying to avoid duplicates. On missing access, unsupported schema, ambiguous target or conflict, report the concrete condition; do not substitute another board, field or status. Summarize actual changes with the board and issue/PR links, and identify any unperformed action.
