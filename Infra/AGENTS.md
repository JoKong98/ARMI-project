# AGENTS.md

This directory keeps Infra-only conventions and context in `docs/`.

## Read First
- For commit message rules, read `docs/working-agreements/commit-rules.md`.
- For merge request and PR rules, read `docs/working-agreements/pr-rules.md`.
- For infrastructure and deployment context, read `docs/project/infra-overview.md`.

## Scope
- These documents apply only to work inside `Infra/`.
- Do not treat them as repository-wide policy unless the user explicitly says so.

## How To Use These Docs
- Treat the files above as the source of truth for Infra conventions.
- If a rule file still contains placeholders or TODO sections, do not invent missing policy. Call out the gap and ask the user or mark it as pending.
- Keep new Infra rules in those docs instead of expanding this file unless the rule must apply to every Infra task.

## Security
- Do not store secrets, real tokens, private keys, or live environment values in these documents.
- Keep server-specific sensitive data out of Infra docs; use placeholders and structural descriptions only.

## Change Scope
- Keep documentation updates focused and consistent with the current Infra state.
- Do not claim deployment is complete unless the relevant runtime verification was actually performed.
