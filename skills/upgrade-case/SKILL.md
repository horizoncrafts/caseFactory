---
name: upgrade-case
description: Updates selected mockup copies in an existing Case Factory case. Use for library upgrades, case data migrations, or checking whether local edits need to be preserved.
---

# Upgrade a case

Read `README.md` and `AGENTS.md` at the repo root. Work only on requested services.

1. Read `cases/NAME/mockups/SERVICE/VERSION` in full. Its first line identifies the
   source content. Run `uv run scripts/version.py DIRECTORY` separately on that copy
   and on `library/mockups/SERVICE`. Never use `--write` on a copy.
2. **Stop before replacement** if the copy has annotations, a missing version, or a
   hash mismatch. Show the notes and affected files. Get explicit approval for how to
   preserve or discard local edits. A stale library version must be fixed in the library.
3. Skip matching versions. Different hashes do not indicate age. Find the copied hash in
   the library `CHANGELOG.md`. Read intervening entries in migration order. If history
   is ambiguous, compare files and resolve the intended direction before proceeding.
4. Copy the whole case into a fresh temporary parent, retaining the case directory name.
   Replace only the selected mockup directories in this staged copy. Use fresh copies
   without caches, not an overlay. Verify their hashes before reapplying approved edits.
   Annotate retained edits below the new hash and document them in the copied changelog.
5. Preserve ports, Compose overrides, and all case data except documented **Data schema
   change** migrations. Apply those migrations to the staged data only. Update any affected
   scenario links and `cross_references`. Never reseed data from templates.
6. Run [Verify a case](../build-case/SKILL.md#verify-a-case) against the staged directory.
   On failure, leave the original unchanged. Review the staged diff against the original.
   Stop if the original changed during verification.
7. Apply only the verified differences. Keep the original available for rollback until the
   final layout and reference checks pass. Report old and new hashes, migrations, preserved
   edits, and verification results.

For an unedited copy with no schema migration, the CLI stages and verifies the replacement:
`uv run python -m scripts.case_factory upgrade NAME SERVICE [SERVICE ...]`.
It deliberately stops on local changes, ambiguous version history, and schema changes; follow the
manual workflow above for those cases.
