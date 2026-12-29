# Budget variance

**Question:** why did we spend more or less than planned?

A finance team writes this comment every month. The agents explain each large difference with a source, and mark it for follow-up if no document gives the reason.

| Part | Content |
|---|---|
| `data` | Example data for the tables `budget.accounts` and `budget.postings` |
| `knowledge/finance_memos.md` | Eight finance memos, FM-1 to FM-8 |
| `mcp_server.py` | Tools: `list_variances`, `get_drivers` |
| `use_case.py` | Instructions for the agents and the checks of the reviewer |

## Who decides what

- **Tools** calculate the differences and show which vendor caused them. An account needs a comment from 5,000 EUR and 10 percent.
- **The specialist** reads the memos of one account at a time and names the cause: one-off, temporary, timing or unknown.
- **The analyst** writes the summary for the finance director.
- **Fixed rules** refuse a memo that does not explain the change, and numbers that are not in the facts.

## Months to try

| Month | Expected | Why |
|---|---|---|
| 2026-10 | Ready | One account needs a comment, and a memo explains it |
| 2026-11 | Needs follow up | Three accounts are explained. Energy costs 70 percent more, but the memo expects no increase |
