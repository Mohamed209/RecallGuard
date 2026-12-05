---
name: forget
description: Retire one retained project memory by ID.
argument-hint: "<memory-id>"
disable-model-invocation: true
---

Retire the exact memory ID provided after `/recallguard:forget`. The supplied argument is `$ARGUMENTS`.

1. Accept only a 12-character lowercase hexadecimal ID matching `^[0-9a-f]{12}$`.
2. If it does not match, explain the expected format and stop. Never interpolate arbitrary text into a shell command.
3. Run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/runtime/recall.py" retire '<validated-12-char-id>'
```

Do not delete unrelated memory or the event history. Confirm the resulting status.
