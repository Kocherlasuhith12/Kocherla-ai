# Voice-command routing: rules (2026-12-20)

Text-level benchmark (transcripts, not audio). The dataset was written by the developer, so these
numbers are an upper bound until commands from real users are added.

- Commands: **88/88** routed to the right action and arguments
- Conversation wrongly turned into an action: **0/13**
- Routed by: {'rules': 88, 'llm': 0, 'none': 13}

| Group | Correct |
|---|---|
| conversation | 13/13 |
| en/script | 38/38 |
| hi/mixed | 2/2 |
| hi/roman | 7/7 |
| hi/script | 13/13 |
| te/mixed | 2/2 |
| te/roman | 10/10 |
| te/script | 16/16 |

## Errors

| Text | Expected | Got | Router |
|---|---|---|---|
