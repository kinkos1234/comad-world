import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


review = load('astra_review', 'skills/comad-pr-review/scripts/review.py')
healer = load('astra_healer', 'skills/comad-ci-healer/scripts/healer.py')
SHA = 'a' * 40
BASE = 'b' * 40
META = {'headRefOid': SHA, 'baseRefOid': BASE, 'url': 'https://github.com/o/r/pull/1', 'title': 'test', 'state': 'OPEN'}
DIFF = 'diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-old\n+new\n'


class ReviewTests(unittest.TestCase):
    def test_collect_pinned_diff_and_report(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(review, 'gh', side_effect=[json.dumps(META), DIFF, json.dumps(META)]) as gh:
            bundle = review.collect('o/r', 1, tmp)
            self.assertIn(BASE + '...' + SHA, gh.call_args_list[1].args[1])
            self.assertEqual(bundle['status'], 'awaiting_agent_review')
            findings = Path(tmp) / 'findings.json'
            findings.write_text(json.dumps({'head_sha': SHA, 'base_sha': BASE, 'verdict': 'comment', 'summary': 'Reviewed', 'findings': [{'file': 'a.py', 'line': 1, 'severity': 'major', 'axis': 'correctness', 'title': 'Bug', 'detail': 'Fails on input', 'evidence': 'new omits guard', 'verification': 'confirmed'}]}))
            with patch.object(review, 'gh', return_value=json.dumps(META)):
                result = review.report(Path(tmp) / 'evidence.json', findings, Path(tmp) / 'report.md')
                review.mark_reviewed(Path(tmp) / 'evidence.json', Path(tmp) / 'state')
            self.assertEqual(result['findings'], 1)
            self.assertIn(SHA, (Path(tmp) / 'report.md').read_text())
            with patch.object(review, 'gh', return_value=json.dumps([dict(META, number=1)])):
                self.assertEqual(review.poll(['o/r'], Path(tmp) / 'state'), [])

    def test_corrupt_marker_is_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            stamp = review.hashlib.sha256(f'o/r#1#{SHA}#{BASE}'.encode()).hexdigest()
            marker = Path(tmp) / (stamp + '.json')
            for content in ('', '{}', '{"schema_version":1,"status":"completed"}'):
                marker.write_text(content)
                with patch.object(review, 'gh', return_value=json.dumps([dict(META, number=1)])):
                    self.assertEqual(len(review.poll(['o/r'], tmp)), 1)

    def test_stale_collect_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(review, 'gh', side_effect=[json.dumps(META), DIFF, json.dumps(dict(META, headRefOid='c' * 40))]):
            with self.assertRaisesRegex(ValueError, 'Stale'):
                review.collect('o/r', 1, tmp)
            self.assertFalse((Path(tmp) / 'evidence.json').exists())

    def test_size_limit_and_partial_no_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(review, 'gh', side_effect=[json.dumps(META), DIFF]):
                with self.assertRaisesRegex(ValueError, 'exceeds'):
                    review.collect('o/r', 1, tmp, 10)
            with patch.object(review, 'gh', side_effect=[json.dumps(META), DIFF, json.dumps(META)]):
                self.assertTrue(review.collect('o/r', 1, tmp, 10, True)['truncated'])
            findings = Path(tmp) / 'f.json'
            findings.write_text(json.dumps({'head_sha': SHA, 'base_sha': BASE, 'verdict': 'approve', 'summary': 'done', 'findings': []}))
            with self.assertRaisesRegex(ValueError, 'truncated'):
                review.report(Path(tmp) / 'evidence.json', findings, Path(tmp) / 'r.md')

    def test_stale_findings_cannot_be_relabelled(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(review, 'gh', side_effect=[json.dumps(META), DIFF, json.dumps(META)]):
                review.collect('o/r', 1, tmp)
            findings = Path(tmp) / 'f.json'
            findings.write_text(json.dumps({'head_sha': 'c' * 40, 'base_sha': BASE, 'verdict': 'comment', 'summary': 'x', 'findings': []}))
            with self.assertRaisesRegex(ValueError, 'match evidence'):
                review.report(Path(tmp) / 'evidence.json', findings, Path(tmp) / 'r.md')


class HealerTests(unittest.TestCase):
    def test_categories(self):
        examples = {'deploy': 'deployment failed', 'lint': 'eslint error', 'build': 'error TS1234', 'test': 'AssertionError', 'flaky': 'ECONNRESET', 'unknown': 'nothing useful'}
        for category, log in examples.items():
            with self.subTest(category=category):
                self.assertEqual(healer.classify(log)['category'], category)
        self.assertEqual(healer.classify('deployment failed; eslint error')['action'], 'escalate')

    def test_collect_exact_attempt_and_plan(self):
        meta = {'status': 'completed', 'conclusion': 'failure', 'head_sha': SHA, 'run_attempt': 3, 'head_branch': 'fix', 'html_url': 'https://example.com/run'}
        with tempfile.TemporaryDirectory() as tmp, patch.object(healer, 'gh', side_effect=[json.dumps(meta), 'error TS1234\n' * 20]) as gh:
            result = healer.collect('o/r', 2, tmp, 50)
            self.assertTrue(result['truncated'])
            self.assertEqual(result['head_sha'], SHA)
            self.assertIn(3, gh.call_args_list[1].args)
            self.assertIn(SHA, (Path(tmp) / 'plan.md').read_text())

    def test_dedup_and_bounded_retry(self):
        evidence = {'repo': 'o/r', 'run_id': 2, 'head_sha': SHA}
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(healer.transition(evidence, tmp, 'claim')['attempts'], 1)
            with self.assertRaises(ValueError):
                healer.transition(evidence, tmp, 'claim')
            healer.transition(evidence, tmp, 'failed')
            self.assertEqual(healer.transition(evidence, tmp, 'claim')['attempts'], 2)
            healer.transition(evidence, tmp, 'failed')
            with self.assertRaises(ValueError):
                healer.transition(evidence, tmp, 'claim')
            other_repo = dict(evidence, repo='other/r')
            self.assertEqual(healer.transition(other_repo, tmp, 'claim')['attempts'], 1)

    def test_poll_age_and_completed_filter(self):
        evidence = {'repo': 'o/r', 'run_id': 2, 'head_sha': SHA}
        runs = [{'databaseId': 2, 'headSha': SHA, 'createdAt': healer.datetime.now(healer.timezone.utc).isoformat(), 'url': 'x'}, {'databaseId': 3, 'headSha': SHA, 'createdAt': '2000-01-01T00:00:00Z', 'url': 'x'}]
        with tempfile.TemporaryDirectory() as tmp, patch.object(healer, 'gh', return_value=json.dumps(runs)):
            self.assertEqual(len(healer.poll(['o/r'], tmp)), 1)
            healer.transition(evidence, tmp, 'claim')
            healer.transition(evidence, tmp, 'completed')
            self.assertEqual(healer.poll(['o/r'], tmp), [])

    def test_custom_budget_and_expired_claim_recovery(self):
        evidence = {'repo': 'o/r', 'run_id': 2, 'head_sha': SHA}
        runs = [{'databaseId': 2, 'headSha': SHA, 'createdAt': healer.datetime.now(healer.timezone.utc).isoformat(), 'url': 'x'}]
        with tempfile.TemporaryDirectory() as tmp, patch.object(healer, 'gh', return_value=json.dumps(runs)):
            for _ in range(2):
                healer.transition(evidence, tmp, 'claim', 3)
                healer.transition(evidence, tmp, 'failed', 3)
            self.assertEqual(len(healer.poll(['o/r'], tmp, max_attempts=3)), 1)
            healer.transition(evidence, tmp, 'claim', 3)
            path = Path(tmp) / 'state.json'
            state = json.loads(path.read_text())
            state[healer.key(evidence)]['updated_at'] = '2000-01-01T00:00:00+00:00'
            path.write_text(json.dumps(state))
            result = healer.poll(['o/r'], tmp, max_attempts=3)
            self.assertTrue(result[0]['requires_recovery'])
            with self.assertRaises(ValueError):
                healer.transition(evidence, tmp, 'claim', 3)

    def test_prepare_checks_commit_and_destination(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(healer.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, stdout=SHA + '\n')) as run:
            result = healer.prepare({'head_sha': SHA}, tmp, Path(tmp) / 'new')
            self.assertEqual(result['head_sha'], SHA)
            self.assertIn('--detach', run.call_args_list[1].args[0])
            with self.assertRaises(ValueError):
                healer.prepare({'head_sha': SHA}, tmp, tmp)

    def test_gh_errors_not_silent_success(self):
        with patch.object(healer.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, stdout='', stderr='private detail')):
            with self.assertRaisesRegex(ValueError, 'gh failed'):
                healer.gh('run', 'list')


if __name__ == '__main__':
    unittest.main()
