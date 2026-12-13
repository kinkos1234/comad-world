import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('dream_test',ROOT/'skills/comad-dream/scripts/dream.py')
dream=importlib.util.module_from_spec(spec)
previous=sys.dont_write_bytecode;sys.dont_write_bytecode=True
spec.loader.exec_module(dream);sys.dont_write_bytecode=previous

class DreamTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name).resolve()
        self.home=self.root/'codex';self.home.mkdir()
        self.directory=self.root/'project/.comad/memory';self.directory.mkdir(parents=True)
    def tearDown(self):self.temp.cleanup()
    def write(self,name,text):(self.directory/name).write_text(text)
    def test_duplicates_index_archive_restore(self):
        self.write('a.md','Preserve trap abc123 2026-09-10\n')
        self.write('b.md','Preserve trap abc123 2026-09-10\n')
        self.write('MEMORY.md','# Keep this prose\n- [B](b.md)\n')
        before=dream.snapshot(self.directory)
        result=dream.run(self.directory,self.home,apply=True)
        self.assertEqual(result['stats']['archived_files'],1)
        self.assertFalse((self.directory/'b.md').exists())
        self.assertIn('[B](a.md)',(self.directory/'MEMORY.md').read_text())
        self.assertEqual((Path(result['backup'])/'b.md').read_bytes(),before['b.md'])
        self.assertEqual(dream.run(self.directory,self.home,apply=True)['status'],'unchanged')
        dream.restore(self.directory,self.home,result['run'])
        self.assertEqual(dream.snapshot(self.directory),before)
    def test_semantic_plan_preserves_original_and_maps_links(self):
        self.write('a.md','Rule A\n');self.write('b.md','Trap B abc123\n')
        self.write('MEMORY.md','# Index\n[B](b.md)\n')
        before=dream.snapshot(self.directory)
        plan={'expected':dream.hashes(before),'writes':{'a.md':'Rule A\nTrap B abc123\n'},'archives':['b.md'],'remap':{'b.md':'a.md'}}
        result=dream.run(self.directory,self.home,plan,True)
        self.assertIn('abc123',(self.directory/'a.md').read_text())
        self.assertEqual(result['stats']['archived_files'],2)
        self.assertIn('[B](a.md)',(self.directory/'MEMORY.md').read_text())
        self.write('a.md','user changed\n')
        with self.assertRaises(dream.DreamError):dream.restore(self.directory,self.home,result['run'])
        self.assertEqual((self.directory/'a.md').read_text(),'user changed\n')
    def test_stale_plan_rejected(self):
        self.write('a.md','old')
        plan={'expected':dream.hashes(dream.snapshot(self.directory)),'writes':{'a.md':'new'}}
        self.write('a.md','concurrent')
        with self.assertRaises(dream.DreamError):dream.run(self.directory,self.home,plan,True)
        self.assertEqual((self.directory/'a.md').read_text(),'concurrent')
    def test_claude_symlink_and_traversal_rejected(self):
        claude=self.root/'.claude/.comad/memory';claude.mkdir(parents=True)
        with self.assertRaises(dream.DreamError):dream.run(claude,self.home,apply=True)
        (self.directory/'escape.md').symlink_to(self.root/'missing')
        with self.assertRaises(dream.DreamError):dream.run(self.directory,self.home)
        with self.assertRaises(dream.DreamError):dream.basename('../escape.md')
    def test_long_notes_are_preserved_for_semantic_review(self):
        text='unique fact\n'*151;self.write('long.md',text)
        result=dream.run(self.directory,self.home,apply=True)
        self.assertTrue(result['review_needed'])
        self.assertEqual((self.directory/'long.md').read_text(),text)
    def test_failure_rolls_back(self):
        self.write('a.md','same');self.write('b.md','same')
        before=dream.snapshot(self.directory);actual=dream.atomic_write
        failed=False
        def fail_once(path,data):
            nonlocal failed
            if path==self.directory/'MEMORY.md' and not failed:
                failed=True;raise OSError('injected')
            return actual(path,data)
        with patch.object(dream,'atomic_write',side_effect=fail_once):
            with self.assertRaises(OSError):dream.run(self.directory,self.home,apply=True)
        self.assertEqual(dream.snapshot(self.directory),before)
    def test_space_name_index_is_idempotent(self):
        self.write('some note.md','unique fact')
        dream.run(self.directory,self.home,apply=True)
        result=dream.run(self.directory,self.home,apply=True)
        self.assertEqual(result['status'],'unchanged')
        self.assertEqual(result['dangling_links'],[])
    def test_mid_apply_edit_is_not_deleted(self):
        self.write('a.md','same');self.write('b.md','same')
        actual=dream.atomic_write
        def concurrent_edit(path,data):
            actual(path,data)
            if path==self.directory/'MEMORY.md':
                self.write('b.md','unique concurrent edit')
        with patch.object(dream,'atomic_write',side_effect=concurrent_edit):
            with self.assertRaises(dream.DreamError):dream.run(self.directory,self.home,apply=True)
        self.assertEqual((self.directory/'b.md').read_text(),'unique concurrent edit')
    def test_wikilink_and_targeted_index_repair(self):
        self.write('a.md','same');self.write('b.md','same')
        self.write('MEMORY.md','# Keep heading\n[[b]]\n[Old](missing.md)\n')
        dream.run(self.directory,self.home,apply=True)
        self.assertIn('[[a.md]]',(self.directory/'MEMORY.md').read_text())
        plan={'expected':dream.hashes(dream.snapshot(self.directory)),
              'index_edits':[{'old':'[Old](missing.md)','new':'[Current](a.md)'}]}
        result=dream.run(self.directory,self.home,plan,True)
        self.assertEqual(result['after']['dangling_links'],[])
        self.assertTrue((self.directory/'MEMORY.md').read_text().startswith('# Keep heading'))
    def test_compression_plan_keeps_original_history(self):
        original='Current rule abc123\n'+'old narrative\n'*151
        self.write('history.md',original)
        plan={'expected':dream.hashes(dream.snapshot(self.directory)),
              'writes':{'history.md':'Current rule abc123\nOriginal history retained in dream archives.\n'}}
        result=dream.run(self.directory,self.home,plan,True)
        self.assertEqual(result['after']['long_files'],[])
        archive=self.directory/'archives'/result['run']/'history.md'
        self.assertEqual(archive.read_text(),original)
        self.assertIn('abc123',(self.directory/'history.md').read_text())
    def test_limits(self):
        self.write('huge.md','x\n'*8001)
        with self.assertRaises(dream.DreamError):dream.run(self.directory,self.home)

if __name__=='__main__':unittest.main()
