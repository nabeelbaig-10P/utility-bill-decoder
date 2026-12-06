# AI usage artifacts

| What the challenge asks for | Where it is |
|---|---|
| Coding-agent prompts | The instruction files in this folder (`root_CLAUDE.md`, `tasks.md`, `billdecoder_CLAUDE.md`, `app_CLAUDE.md`) plus the Claude Code session transcripts in `claude_code_sessions/` |
| AI API prompts (prompts sent to models by the solution) | `source/prompts/`, one file per prompt |
| LLM trajectory (every LLM API call) | `source/logs/trajectory.jsonl` |

## Files here

- `root_CLAUDE.md`: copy of the repo-root `CLAUDE.md` (project rules for the coding agent).
- `tasks.md`: copy of the repo-root work plan.
- `billdecoder_CLAUDE.md`: copy of `source/billdecoder/CLAUDE.md`.
- `app_CLAUDE.md`: copy of `source/app/CLAUDE.md`.
- `claude_code_sessions/`: Claude Code session transcripts (`.jsonl`). They are copied from
  `~/.claude/projects/-home-nabeel-workspace-ai-utility-bill-decoder/` (top-level `.jsonl` files only).
  They were scanned for API key patterns before being committed.

The copies are snapshots. The originals in the repo are the source of truth.
