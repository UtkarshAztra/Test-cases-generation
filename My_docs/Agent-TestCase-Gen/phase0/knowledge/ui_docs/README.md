# UI docs (to be confirmed with the team)

This folder is for Aurora's UI documentation. The agent turns it into a **page model**: menus, pages, fields, buttons and messages.

**Proposed format (not yet confirmed):** one folder per page, with:

```
ui_docs/
└── supply-protection/
    ├── page.md          # text description: how to reach the page, fields, buttons, messages
    └── screens/         # screenshots of the page (PNG), optional
        ├── default.png
        └── error-state.png
```

- The text description is the main source. Screenshots help the agent name buttons and messages exactly as they appear on screen.
- When a page has no UI doc, the agent works only from the story and the Figma screens, and writes down every guess as an assumption (A1, A2, …).

**Still to confirm:** whether real UI docs exist, what format they're in, and whether screenshots come with them.
