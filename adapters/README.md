# Comad Cross-Client Adapters (Frontier-Lean v2.0)

Self-contained adapters connecting **Claude Code**, **Codex (Astra)**, and **Google Antigravity (Gemini)** over a single shared continuity and boundary core.

## Design Principles

- **Frontier-Lean Always-On Rules (`<= 3.5 KB`)**: Strip verbose coding platitudes, forced subagent downgrades, and regex prose policing so frontier models retain full reasoning autonomy.
- **3x3 Symmetric Continuity + Zero-LLM Auto-Checkpoint**: A single `core/runtime/memory_bridge.py` resolves project & git worktree state across `~/.claude`, `~/.codex`, `~/.gemini`, and `<repo>/.comad/`. Even when a window is closed without an explicit handoff, the `Stop` hook records a 20ms deterministic checkpoint (`branch`, `HEAD`, dirty files, secret-redacted goal hint) for the next client.
- **Deterministic Physical Boundaries Only**: Enforce only irreversible execution boundaries (`destroy-gate`, `no-env-commit`, and native `ask`/`force_ask` `deploy-approval`) plus secret-free MCP launching (`brain_mcp.py`).
- **Single-Source 34 Skills**: Maintained once under `core/skills/` and rendered deterministically via `core/sync_skills.py` into `claude/`, `astra/`, and `gemini/`.

## Usage

```bash
# Preview dry-run installation plan across all 3 clients
python3 adapters/install-all.py

# Apply transactional installation (creates rollback backups automatically)
python3 adapters/install-all.py --apply

# Run unified 3-client health, SHA-256 parity, budget, and outcome doctor
python3 adapters/install-all.py --doctor --outcomes

# Run full 158-test verification suite
(cd adapters/gemini && python3 -m unittest discover -s tests)
(cd adapters/astra && python3 -m unittest discover -s tests)
(cd adapters && python3 -m unittest discover -s tests -p "test_cross_client_continuity.py")
```
