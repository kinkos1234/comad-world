# Memory FTS port review

Independent read-only review found cache/source symlink ancestor escapes and CRLF metadata parsing. Resolved containment checks and newline normalization added. SHA-256 detects same-second edits; empty/deleted sources purge cached facts; trace requires live scope.

Ported sync/search/trace with stats and filters. Not ported: Claude quota/transcript estimator, kb_* graph extraction/consolidation, Ollama embeddings, dream. These are independent dependencies and are not equivalent to the existing Brain graph.

33 unit tests passed; real Programmer scope indexed 29 facts, returned 10 search matches, traced current source, and preserved all source Markdown hashes. No new desktop hook dispatch was verified.
