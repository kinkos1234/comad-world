import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kb = load('knowledge_completion', 'skills/comad-memory/scripts/knowledge.py')
learn = load('learning_completion', 'skills/comad-learn/scripts/learn.py')


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.source = self.root / 'memory.md'
        self.source.write_text('Project facts\nUse Python\nKeep evidence\n')
        self.files = {str(self.source): str(self.root)}
        self.db = kb.connect(self.root / 'kb.sqlite')
        self.addCleanup(self.db.close)

    def fact(self, line=2):
        return {'kind': 'constraint', 'summary': self.source.read_text().splitlines()[line-1],
                'citation': {'path': str(self.source), 'sha256': kb.memory.digest(self.source.read_bytes()),
                             'start_line': line, 'end_line': line,
                             'quote': self.source.read_text().splitlines()[line-1]}}

    def test_atomic_idempotent_import(self):
        fact = self.fact()
        result = kb.import_batch(self.db, {'facts': [fact]}, self.files)
        self.assertEqual(result, kb.import_batch(self.db, {'facts': [fact]}, self.files))
        self.assertEqual(self.db.execute('SELECT count(*) FROM kb_facts').fetchone()[0], 1)
        with self.assertRaises(ValueError):
            kb.import_batch(self.db, {'facts': [self.fact(3)], 'edges': [
                {'source': 'missing', 'target': result['fact_ids'][0], 'relation': 'RELATED', 'rationale': 'a'}]}, self.files)
        self.assertEqual(self.db.execute('SELECT count(*) FROM kb_facts').fetchone()[0], 1)
        invalid = dict(fact, id='invented')
        with self.assertRaises(ValueError):
            kb.import_batch(self.db, {'facts': [invalid]}, self.files)

    def test_stale_scope_and_quote(self):
        fid = kb.import_batch(self.db, {'facts': [self.fact()]}, self.files)['fact_ids'][0]
        self.assertEqual(len(kb.query(self.db, 'Python', self.files)), 1)
        self.assertEqual(kb.trace(self.db, fid, {})['source_status'], 'out_of_scope')
        bad = self.fact()
        bad['citation']['quote'] = 'invented'
        with self.assertRaises(ValueError):
            kb.import_batch(self.db, {'facts': [bad]}, self.files)
        self.source.write_text('changed')
        self.assertEqual(kb.query(self.db, 'Python', self.files), [])
        self.assertEqual(kb.trace(self.db, fid, self.files)['source_status'], 'changed')
        with self.assertRaises(ValueError):
            kb.traverse(self.db, fid, self.files)

    def test_local_provider_refuses_redirect(self):
        with self.assertRaises(ValueError):
            kb.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.invalid')

    def test_semantic_model_cache_and_unavailable(self):
        kb.import_batch(self.db, {'facts': [self.fact()]}, self.files)
        with patch.object(kb, 'provider', return_value='local:model:v1'), patch.object(kb, 'embed', return_value=[1.0, 0.0]) as embedding:
            result = kb.semantic(self.db, 'Python', self.files)
            self.assertEqual(result['matches'][0]['score'], 1.0)
            self.assertEqual(embedding.call_count, 2)
            kb.semantic(self.db, 'Python', self.files)
            self.assertEqual(embedding.call_count, 3)
        with patch.object(kb, 'provider', return_value='local:model:v2'), patch.object(kb, 'embed', return_value=[0.0, 1.0]) as embedding:
            kb.semantic(self.db, 'Python', self.files)
            self.assertEqual(embedding.call_count, 2)
        with patch.object(kb, 'provider', side_effect=OSError('unavailable')):
            with self.assertRaises(OSError):
                kb.semantic(self.db, 'Python', self.files)
        self.assertEqual(len(kb.query(self.db, 'Python', self.files)), 1)

    def test_graph_bounds_cycles_and_conflict(self):
        facts = [kb.prepare_fact(self.fact(line), self.files) for line in (1, 2, 3)]
        edges = [{'source': facts[i]['id'], 'target': facts[(i+1)%3]['id'],
                  'relation': 'RELATED', 'rationale': 'reviewed'} for i in range(3)]
        kb.import_batch(self.db, {'facts': facts, 'edges': edges}, self.files)
        result = kb.traverse(self.db, facts[0]['id'], self.files, hops=5)
        self.assertEqual(len(result['nodes']), 3)
        self.assertEqual(len(result['edges']), 3)
        result = kb.traverse(self.db, facts[0]['id'], self.files, limit=2)
        self.assertEqual(len(result['nodes']), 2)
        self.assertTrue(result['truncated'])
        with self.assertRaises(ValueError):
            kb.traverse(self.db, facts[0]['id'], self.files, hops=6)
        with self.assertRaises(ValueError):
            kb.import_batch(self.db, {'facts': [], 'edges': [dict(edges[0], rationale='changed')]}, self.files)


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        for args in [('init', '-q'), ('config', 'user.email', 'tests@example.invalid'),
                     ('config', 'user.name', 'Tests'), ('commit', '--allow-empty', '-qm', 'fix: evidence')]:
            subprocess.run(['git', '-C', str(self.repo), *args], check=True, capture_output=True)
        self.commit = learn.git(self.repo, 'rev-parse', 'HEAD')
        self.queue = self.root / 'pending'
        self.queue.mkdir()
        self.path = self.queue / 'record.json'
        self.record = {'schema_version': 1, 'status': 'pending', 'kind': 'fix', 'repo': str(self.repo),
                       'commit': self.commit, 'future_field': {'preserve': True}}
        self.path.write_text(json.dumps(self.record))
        self.db = learn.connect(self.root / 'ledger.sqlite')
        self.addCleanup(self.db.close)

    def test_resolution_idempotent_immutable_conflict(self):
        original = self.path.read_bytes()
        decision = {'outcome': 'rejected', 'reason': 'No reusable lesson in reviewed evidence'}
        self.assertFalse(learn.resolve(self.db, self.path, decision)['idempotent'])
        self.assertTrue(learn.resolve(self.db, self.path, decision)['idempotent'])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(learn.pending(self.db, self.queue)['counts']['rejected'], 1)
        with self.assertRaises(ValueError):
            learn.resolve(self.db, self.path, dict(decision, reason='different'))
        snapshot = json.loads(self.db.execute('SELECT record_json FROM resolutions').fetchone()[0])
        self.assertEqual(snapshot['future_field'], {'preserve': True})
        self.path.write_text(json.dumps(dict(self.record, extra=True)))
        self.assertEqual(learn.pending(self.db, self.queue)['counts']['conflict'], 1)
        with self.assertRaises(ValueError):
            learn.resolve(self.db, self.path, decision)

    def test_deferred_revisit_preserves_history(self):
        deferred = {'outcome': 'deferred', 'reason': 'Need evidence review'}
        final = {'outcome': 'rejected', 'reason': 'Evidence reviewed; no reusable lesson'}
        learn.resolve(self.db, self.path, deferred)
        with self.assertRaises(ValueError):
            learn.resolve(self.db, self.path, final)
        learn.resolve(self.db, self.path, final, revisit=True)
        self.assertTrue(learn.resolve(self.db, self.path, final, revisit=True)['idempotent'])
        prior = self.db.execute('SELECT disposition_json FROM resolution_history').fetchall()
        self.assertEqual([json.loads(row[0]) for row in prior], [deferred])
        self.assertEqual(learn.pending(self.db, self.queue)['counts']['rejected'], 1)
        with self.assertRaises(ValueError):
            learn.resolve(self.db, self.path, deferred, revisit=True)

    def test_retained_requires_real_lesson_and_commit(self):
        decision = {'outcome': 'retained', 'reason': 'Grounded in inspected commit'}
        with self.assertRaises(ValueError):
            learn.resolve(self.db, self.path, decision)
        lesson = self.repo / '.comad/memory/lesson.md'
        lesson.parent.mkdir(parents=True)
        lesson.write_text('Trigger and prevention, evidenced by ' + self.commit)
        decision['lesson'] = {'path': str(lesson), 'sha256': learn.digest(lesson.read_bytes())}
        self.assertFalse(learn.resolve(self.db, self.path, decision)['idempotent'])
        self.assertEqual(learn.pending(self.db, self.queue)['counts']['retained'], 1)
        invalid = dict(self.record, commit='0'*40)
        with self.assertRaises(ValueError):
            learn.evidence(invalid)


if __name__ == '__main__':
    unittest.main()
