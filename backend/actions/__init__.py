"""KOCHERLA Action Engine: device automation behind the permission-controlled tool registry.

backend/tools/registry.py  the engine core: schemas, validation, permissions, confirmation,
                           execution, result verification and the audit log
backend/actions/schema.py  parameter schemas (a JSON-Schema subset) and validation
backend/actions/media.py   local music library and player; media keys for other players
backend/actions/system.py  system volume, application launch/close, YouTube in the browser
backend/actions/routines.py  user-configurable multi-step routines
backend/actions/commands.py  multilingual command rules (English, Telugu, Hindi, romanised)
backend/actions/router.py  intent router: rules first, then an optional local-LLM classifier
backend/actions/phrases.py   localised spoken results

See docs/actions.md.
"""
