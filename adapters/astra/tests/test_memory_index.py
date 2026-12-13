import importlib.util
from pathlib import Path
from contextlib import closing
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('memory_index', Path(__file__).resolve().parents[1] / 'skills/comad-memory/scripts/memory.py')
m = importlib.util.module_from_spec(SPEC)
import sys
previous_bytecode = sys.dont_write_bytecode
sys.dont_write_bytecode = True
SPEC.loader.exec_module(m)
sys.dont_write_bytecode = previous_bytecode

class MemoryIndexTests(unittest.TestCase):
    def test_crlf_metadata(self):
        fields, body=m.metadata('---\r\ntype: feedback\r\n---\r\nbody')
        self.assertEqual(fields['type'],'feedback')
        self.assertEqual(body,'body')

    def test_updates_deletions_empty_and_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'feedback_rule.md'
            p.write_text('---\ntype: feedback\nname: Rule\n---\n한국어 Astra rule')
            files={str(p): 'project'}
            with closing(m.connect(Path(tmp)/'cache.sqlite')) as db:
                self.assertEqual(m.sync(db,files)['inserted'],1)
                hit=m.search(db,'한국어 Astra',kind='feedback',project='project')[0]
                self.assertFalse(m.trace(db,hit['fact_id'],files)['changed_since_sync'])
                p.write_text('Changed immediately')
                self.assertTrue(m.trace(db,hit['fact_id'],files)['changed_since_sync'])
                self.assertEqual(m.sync(db,files)['updated'],1)
                self.assertEqual(m.search(db,'한국어'),[])
                p.write_text('')
                self.assertEqual(m.sync(db,files)['removed'],1)
                p.write_text('new fact')
                m.sync(db,files)
                p.unlink()
                with self.assertRaises(OSError): m.trace(db,hit['fact_id'],files)
                self.assertEqual(m.sync(db,{})['removed'],1)
    def test_literal_queries_and_abort_preserves_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'note.md';p.write_text('a quoted term and host:port')
            with closing(m.connect(Path(tmp)/'cache.sqlite')) as db:
                m.sync(db,{str(p): 'p'})
                self.assertEqual(len(m.search(db,'host:port')),1)
                m.search(db,'"quoted" OR') # literal, not raw expression
                with self.assertRaises(OSError): m.sync(db,{str(Path(tmp)/'missing.md'):'p'})
                self.assertEqual(len(m.search(db,'quoted')),1)
                self.assertEqual(m.search(db,'quoted',project='other'),[])

if __name__=='__main__': unittest.main()
