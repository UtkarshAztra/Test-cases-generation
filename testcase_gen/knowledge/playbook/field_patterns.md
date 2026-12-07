<!-- Copied verbatim from My_docs/Agent-TestCase-Gen/agent-idea.md §4.2 -->
### 4.2 Field patterns

| Field type | Scenarios |
|---|---|
| Number | valid, empty, min, max, min − 1, max + 1, one value inside / below / above the range, decimal, text |
| Text | valid, empty, only spaces, max length, max length + 1, special characters |
| Email | valid, empty, missing "@", missing domain |
| Date | valid, empty, wrong format, invalid date (31-Feb) |
| Dropdown | each option, default value |
| Toggle | on, off, effect on other fields |
| Search box | match, no match (empty state), case, max length, clear |
| Save button | disabled until valid, normal save, double click, no changes |
