# Voice-command routing: heldout-rules (2026-12-20)

Text-level benchmark (transcripts, not audio). The dataset was written by the developer, so these
numbers are an upper bound until commands from real users are added.

- Commands: **45/45** routed to the right action and arguments
- Conversation wrongly turned into an action: **0/5**
- Routed by: {'rules': 45, 'llm': 0, 'none': 5}

| Group | Correct |
|---|---|
| conversation | 5/5 |
| en/script | 15/15 |
| hi/mixed | 1/1 |
| hi/roman | 4/4 |
| hi/script | 8/8 |
| te/mixed | 1/1 |
| te/roman | 6/6 |
| te/script | 10/10 |

## Errors

| Text | Expected | Got | Router |
|---|---|---|---|
