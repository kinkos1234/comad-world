# Dream independent review

Scope: Codex-owned dream engine, optional Stop maintenance, skill integration.

Initial findings: late concurrent edit overwritten/deleted, spaces in filenames caused repeated index entries, non-object JSON config could crash Stop. Fixed with per-file expected-byte checks, URL encoded destinations and decoded matching, and validated optional configuration. Regression tests cover all three.

Delta review: no remaining blocking defects in the focused changes.

Accepted limitation: directory locking coordinates Dream processes; per-file checks detect intervening edits but cannot guarantee atomic exclusion against an unrelated editor writing between the check and replacement/deletion. Avoid editing the same memory concurrently during a Dream transaction. Interrupted journals remain for inspection instead of forced rollback over user changes.

Validation includes semantic merge and compression plans retaining original archives, restore conflict handling, exact duplicate/index maintenance, Unicode/space links, wikilinks, targeted index repairs, injected failure rollback, scope limits and a real Stop-to-engine-to-SessionStart test. Actual desktop hook dispatch is not yet verified. Claude memory and existing Codex config/profile/hook definitions were preserved (192 file hashes unchanged).
