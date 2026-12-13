import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLAUDE_BRIDGE = ROOT / "core/runtime/memory_bridge.py"
CLAUDE_LIFECYCLE = ROOT / "claude/runtime/lifecycle.py"
CLAUDE_DEPLOY_GATE = Path.home() / ".claude/hooks/pre-tool-use/deploy-approval-gate.py"
CLAUDE_DESTROY_GATE = Path.home() / ".claude/hooks/pre-tool-use/destroy-gate.py"
CLAUDE_NO_ENV_GATE = Path.home() / ".claude/hooks/pre-tool-use/no-env-commit.py"

CODEX_BRIDGE = ROOT / "astra/runtime/memory_bridge.py"
CODEX_LIFECYCLE = ROOT / "astra/runtime/lifecycle.py"

GEMINI_BRIDGE = ROOT / "gemini/runtime/memory_bridge.py"
GEMINI_LIFECYCLE = ROOT / "gemini/runtime/lifecycle.py"
GEMINI_BOUNDARY = ROOT / "gemini/runtime/boundary_guard.py"


class CrossClientContinuityAndBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()
        self.claude_home = self.base / "claude-home"
        self.codex_home = self.base / "codex-home"
        self.gemini_home = self.base / "gemini-home"
        for d in (self.claude_home, self.codex_home, self.gemini_home):
            d.mkdir(parents=True)
        self.repo = self.base / "demo-project"
        self.repo.mkdir()
        self.other_repo = self.base / "unrelated-project"
        self.other_repo.mkdir()
        for r in (self.repo, self.other_repo):
            subprocess.check_call(["git", "-C", str(r), "init", "-q"])
            subprocess.check_call(["git", "-C", str(r), "config", "user.name", "Test"])
            subprocess.check_call(["git", "-C", str(r), "config", "user.email", "test@example.invalid"])
            subprocess.check_call(["git", "-C", str(r), "-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", "init"])

    def tearDown(self):
        self.temp.cleanup()

    def env(self):
        return {
            **os.environ,
            "CLAUDE_HOME": str(self.claude_home),
            "CODEX_HOME": str(self.codex_home),
            "GEMINI_HOME": str(self.gemini_home),
        }

    def write_handoff(self, checkout, producer, goal, rejected, evidence_cmd):
        head = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "--short", "HEAD"], text=True).strip()
        sessions = checkout / ".comad/sessions"
        sessions.mkdir(parents=True, exist_ok=True)
        stamp = f"2026-12-13-{int(time.time() * 1000) % 1000000:06d}-{producer}"
        path = sessions / f"{stamp}.md"
        path.write_text(
            f"---\nproducer: {producer}\ncreated_at: 2026-12-13T21:00:00+09:00\n"
            f"head_sha: {head}\ngoal: {json.dumps(goal)}\n---\n\n"
            f"## Decisions & Rejected Approaches\n- Rejected: {rejected}\n\n"
            f"## Verified Evidence\n- `{evidence_cmd}` -> PASS at {head}\n\n"
            f"## Next Step & Blockers\n- Continue seamlessly without repeating explanation\n"
        )
        bridge_map = {
            "claude": (CLAUDE_BRIDGE, self.claude_home),
            "codex": (CODEX_BRIDGE, self.codex_home),
            "gemini": (GEMINI_BRIDGE, self.gemini_home),
        }
        script, home = bridge_map[producer]
        cmd = [sys.executable, str(script), "--cwd", str(checkout), "--home", str(home), "--archive", str(path)]
        if producer == "claude":
            cmd.extend(["--client", "claude"])
        out = subprocess.check_output(cmd, env=self.env(), text=True)
        archived = Path(json.loads(out)["archive"])
        self.assertTrue(archived.is_file())
        return path, archived

    def resume_in_client(self, client, cwd):
        if client == "claude":
            payload = json.dumps({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(cwd)})
            out = subprocess.check_output([sys.executable, str(CLAUDE_LIFECYCLE)], input=payload, env=self.env(), text=True)
            return json.loads(out)["hookSpecificOutput"]["additionalContext"]
        if client == "codex":
            payload = json.dumps({"hook_event_name": "SessionStart", "session_id": "s2", "cwd": str(cwd)})
            out = subprocess.check_output([sys.executable, str(CODEX_LIFECYCLE)], input=payload, env=self.env(), text=True)
            return json.loads(out)["hookSpecificOutput"]["additionalContext"]
        if client == "gemini":
            payload = json.dumps({"hookEventName": "SessionStart", "conversationId": "s3", "workspacePaths": [str(cwd)], "cwd": str(cwd)})
            out = subprocess.check_output([sys.executable, str(GEMINI_LIFECYCLE)], input=payload, env=self.env(), text=True)
            parsed = json.loads(out)
            self.assertEqual(list(parsed.keys()), ["injectSteps"])
            return parsed["injectSteps"][0]["systemMessage"]["systemMessage"]
        raise ValueError(client)

    def test_all_6_cross_client_handoff_directions_and_worktree_archive_survival(self):
        # Noise handoff in unrelated repo must never leak into demo-project
        self.write_handoff(self.other_repo, "claude", "UNRELATED_SECRET_GOAL", "none", "pytest")

        directions = [
            ("claude", "codex"),
            ("codex", "gemini"),
            ("gemini", "claude"),
            ("gemini", "codex"),
            ("codex", "claude"),
            ("claude", "gemini"),
        ]
        for idx, (producer, consumer) in enumerate(directions):
            wt = self.base / f"wt-{idx}-{producer}-to-{consumer}"
            subprocess.check_call(["git", "-C", str(self.repo), "worktree", "add", "--detach", str(wt)],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            goal = f"Goal-{idx}: {producer} -> {consumer}"
            _, archived = self.write_handoff(wt, producer, goal, f"rejected-{idx}", f"python3 -m unittest step_{idx}")
            # Remove disposable worktree to prove cross-client private archive discovery across all 6 pairs!
            shutil.rmtree(wt)
            subprocess.check_call(["git", "-C", str(self.repo), "worktree", "prune"])
            time.sleep(0.01)

            injected = self.resume_in_client(consumer, self.repo)
            self.assertIn(str(archived), injected, f"Failed direction {producer} -> {consumer}")
            self.assertNotIn("unrelated-project", injected)
            self.assertIn(goal, archived.read_text())
            self.assertNotIn("approval", archived.read_text().lower())

    def stop_in_client(self, client, cwd, hint):
        # Ensure installed memory_bridge.py exists alongside lifecycle.py inside isolated test homes
        if client == "claude":
            hook_dir = self.claude_home / "hooks/comad-claude"
            hook_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / "core/runtime/memory_bridge.py", hook_dir / "memory_bridge.py")
            shutil.copy2(CLAUDE_LIFECYCLE, hook_dir / "lifecycle.py")
            payload = json.dumps({"hook_event_name": "Stop", "session_id": "s1", "cwd": str(cwd), "lastUserInput": hint})
            subprocess.run([sys.executable, str(hook_dir / "lifecycle.py")], input=payload, env=self.env(), text=True, stdout=subprocess.DEVNULL, check=True)
        elif client == "codex":
            payload = json.dumps({"hook_event_name": "Stop", "session_id": "s2", "cwd": str(cwd), "lastUserInput": hint})
            subprocess.run([sys.executable, str(CODEX_LIFECYCLE)], input=payload, env=self.env(), text=True, stdout=subprocess.DEVNULL, check=True)
        elif client == "gemini":
            payload = json.dumps({"hookEventName": "Stop", "conversationId": "s3", "cwd": str(cwd), "lastUserInput": hint})
            subprocess.run([sys.executable, str(GEMINI_LIFECYCLE)], input=payload, env=self.env(), text=True, stdout=subprocess.DEVNULL, check=True)

    def test_unhanded_window_close_auto_checkpoint_across_all_6_directions(self):
        dirty_file = self.repo / "uncommitted_feature.py"
        dirty_file.write_text("x = 1\n")
        directions = [
            ("gemini", "codex"),
            ("codex", "claude"),
            ("claude", "gemini"),
            ("gemini", "claude"),
            ("claude", "codex"),
            ("codex", "gemini"),
        ]
        for idx, (producer, consumer) in enumerate(directions):
            time.sleep(0.01)
            raw_hint = f"Step-{idx} from {producer} with secret sk-1234567890abcdefghijklmnop"
            self.stop_in_client(producer, self.repo, raw_hint)

            # Repo working tree must not be polluted by checkpoint files
            status = subprocess.check_output(["git", "-C", str(self.repo), "status", "--porcelain"], text=True)
            self.assertEqual(status.strip(), "?? uncommitted_feature.py")

            injected = self.resume_in_client(consumer, self.repo)
            self.assertIn("auto_checkpoint", injected, f"Missing auto_checkpoint for {producer} -> {consumer}")
            self.assertIn(f"producer={producer}", injected)
            self.assertIn("uncommitted_feature.py", injected)
            self.assertIn(f"Step-{idx}", injected)
            self.assertIn("<REDACTED>", injected)
            self.assertNotIn("sk-1234567890", injected)

        # Once an explicit handoff is written afterwards, stale auto_checkpoint is automatically superseded
        time.sleep(0.02)
        self.write_handoff(self.repo, "gemini", "Explicit final handoff", "none", "pytest")
        after_ho = self.resume_in_client("codex", self.repo)
        self.assertNotIn("auto_checkpoint", after_ho)

    def test_gemini_boundary_guard_blocks_catastrophic_and_prompts_deploy_without_false_positives(self):
        def call_guard(cmd):
            payload = json.dumps({"hookEventName": "PreToolUse", "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}})
            out = subprocess.check_output([sys.executable, str(GEMINI_BOUNDARY)], input=payload, text=True)
            return json.loads(out)

        # True positives
        self.assertEqual(call_guard("rm -rf /")["decision"], "deny")
        self.assertEqual(call_guard("sudo rm -rf ~")["decision"], "deny")
        self.assertEqual(call_guard("git add .env .env.production")["decision"], "deny")
        self.assertEqual(call_guard("vercel --prod")["decision"], "force_ask")
        self.assertEqual(call_guard("flyctl deploy -a example-prod-app")["decision"], "force_ask")
        self.assertEqual(call_guard('echo "flyctl deploy" | bash')["decision"], "force_ask")

        # False-positive immunity (read-only inspections mentioning keywords)
        self.assertEqual(call_guard('grep -rn "vercel --prod" docs/'), {})
        self.assertEqual(call_guard("git diff -- scripts/deploy.sh"), {})
        self.assertEqual(call_guard('echo "rm -rf / is dangerous"'), {})
        self.assertEqual(call_guard("git add .env.example README.md"), {})

    def test_claude_deploy_gate_prompts_interactively_and_blocks_headless(self):
        prod_list = self.base / "prod-repos.txt"
        prod_list.write_text(f"{self.repo} push=no\n")
        env = {**self.env(), "HOME": str(self.base), "COMAD_PROD_REPOS": str(prod_list)}

        # Interactive session -> native ask JSON (exit 0), zero regex marker round-trip
        interactive_in = json.dumps({"tool_name": "Bash", "cwd": str(self.repo), "tool_input": {"command": "vercel --prod"}})
        res_i = subprocess.run([sys.executable, str(CLAUDE_DEPLOY_GATE)], input=interactive_in, env=env, text=True, capture_output=True)
        self.assertEqual(res_i.returncode, 0)
        parsed_i = json.loads(res_i.stdout)
        self.assertEqual(parsed_i["hookSpecificOutput"]["permissionDecision"], "ask")

        # Headless sdk-cli session -> hard block (exit 2)
        headless_in = json.dumps({"tool_name": "Bash", "entrypoint": "sdk-cli", "cwd": str(self.repo), "tool_input": {"command": "vercel --prod"}})
        res_h = subprocess.run([sys.executable, str(CLAUDE_DEPLOY_GATE)], input=headless_in, env=env, text=True, capture_output=True)
        self.assertEqual(res_h.returncode, 2)


if __name__ == "__main__":
    unittest.main()
