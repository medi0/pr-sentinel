# Sample review (static analyzers only)

Input `ping.py`:

```python
import os

def run(name, seen=[]):
    seen.append(name)
    os.system('ping ' + name)
```

## PR Sentinel
2 finding(s) (high: 1, medium: 1).

AI review disabled.
Only added Python lines were checked; 0 file(s) skipped.

### `ping.py` line 5
**[high] start_process_with_a_shell** (bandit, high confidence)

Starting a process with a shell, possible injection detected, security issue.

### `ping.py` line 3
**[medium] Do not use mutable data structures for parameter defaults** (ruff, high confidence)

Reported by Ruff.
