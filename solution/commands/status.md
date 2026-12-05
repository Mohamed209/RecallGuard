---
name: status
description: Inspect active, stale, superseded, expired, and failed-attempt project memories.
disable-model-invocation: true
---

Run these commands from the current project root and summarize the output without exposing secrets:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/runtime/recall.py" stats
python3 "${CLAUDE_PLUGIN_ROOT}/runtime/recall.py" list --all
python3 "${CLAUDE_PLUGIN_ROOT}/runtime/recall.py" events --limit 10
```

Explain which memories are active, need revalidation, superseded, expired, or retired. Mention the local database and generated projection paths. Do not claim a stale rule is false; it is only untrusted until revalidated.
