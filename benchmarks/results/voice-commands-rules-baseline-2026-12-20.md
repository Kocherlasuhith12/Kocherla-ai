# Voice-command routing: rules-baseline (2026-12-20)

Text-level benchmark (transcripts, not audio). The dataset was written by the developer, so these
numbers are an upper bound until commands from real users are added.

- Commands: **81/88** routed to the right action and arguments
- Conversation wrongly turned into an action: **1/13**
- Routed by: {'rules': 85, 'llm': 0, 'none': 16}

| Group | Correct |
|---|---|
| conversation | 12/13 |
| en/script | 34/38 |
| hi/mixed | 2/2 |
| hi/roman | 7/7 |
| hi/script | 12/13 |
| te/mixed | 2/2 |
| te/roman | 9/10 |
| te/script | 15/16 |

## Errors

| Text | Expected | Got | Router |
|---|---|---|---|
| what's playing? | {"tool": "media_status", "args": {}} | none | none |
| search youtube for python tutorials | {"tool": "youtube_open", "args": {"query": "python tutorials"}} | none | none |
| wake me up at 7 am | {"tool": "set_alarm", "args": {"at": "07:00"}} | none | none |
| set volume to 30 and play some music | {"multi": [{"tool": "volume_set", "args": {"level": 30}}, {"tool": "media_play", "args": {"query": ""}}]} | tool:volume_set{'level': 30} | rules |
| కోడింగ్ మోడ్ ఆన్ చేయి | {"tool": "run_routine", "args": {"routine": "coding_mode"}} | none | none |
| naaku manchi melody songs vinipinchu | {"tool": "media_play", "args": {"query": "melody"}} | tool:media_play{'query': 'naaku manchi melody', 'shuffle': False} | rules |
| किशोर कुमार के गाने बजाओ | {"tool": "media_play", "args": {"query": "किशोर कुमार"}} | tool:media_play{'query': 'किशोर कुमार के', 'shuffle': False} | rules |
| I watched a youtube video about black holes yesterday | null | tool:youtube_open{'query': 'I watched about black holes yesterday'} | rules |
