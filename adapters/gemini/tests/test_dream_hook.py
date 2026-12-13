import importlib.util
import json
from pathlib import Path
import tempfile
import shutil
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('dream_hook',ROOT/'runtime/lifecycle.py')
lifecycle=importlib.util.module_from_spec(spec);spec.loader.exec_module(lifecycle)

class DreamHookTests(unittest.TestCase):
    def test_stop_runs_maintenance_independent_of_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(lifecycle,'capture',return_value={}), patch.object(lifecycle,'auto_dream') as run:
                self.assertEqual(lifecycle.handle({'hook_event_name':'Stop','cwd':tmp},Path(tmp)),{})
                run.assert_called_once()
    def test_failure_does_not_block_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(lifecycle,'capture',return_value={}), patch.object(lifecycle,'auto_dream',side_effect=ValueError('conflict')):
                result=lifecycle.handle({'hook_event_name':'Stop','cwd':tmp},Path(tmp))
                self.assertIn('deferred',result['systemMessage'])
    def test_disabled_and_sessionstart_do_not_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp);config=home/'.comad/gemini/dream-config.json'
            config.parent.mkdir(parents=True);config.write_text(json.dumps({'enabled':False}))
            self.assertIsNone(lifecycle.auto_dream({'hook_event_name':'Stop','cwd':tmp},home))
            self.assertIsNone(lifecycle.auto_dream({'hook_event_name':'SessionStart','cwd':tmp},home))

    def test_nonobject_config_defers_instead_of_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp).resolve();config=home/'.comad/gemini/dream-config.json'
            config.parent.mkdir(parents=True);config.write_text('[]')
            with patch.object(lifecycle,'capture',return_value={}):
                result=lifecycle.handle({'hook_event_name':'Stop','cwd':str(home)},home)
            self.assertIn('deferred',result['systemMessage'])

    def test_real_stop_engine_and_review_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve();home=base/'codex';project=base/'project'
            directory=project/'.comad/memory';directory.mkdir(parents=True)
            (directory/'a.md').write_text('unique fact\n'*151)
            (directory/'b.md').write_text('unique fact\n'*151)
            engine=home/'skills/comad-dream/scripts/dream.py';engine.parent.mkdir(parents=True)
            shutil.copy2(ROOT/'skills/comad-dream/scripts/dream.py',engine)
            result=lifecycle.handle({'hook_event_name':'Stop','cwd':str(project)},home)
            self.assertEqual(result,{})
            self.assertFalse((directory/'b.md').exists())
            reports=list((home/'.comad/gemini/dream-reports').glob('*.json'))
            self.assertEqual(len(reports),1)
            self.assertTrue(json.loads(reports[0].read_text())['review_needed'])
            context=lifecycle.memory_context({'cwd':str(project)},home)
            self.assertIn('comad-dream',context)
            self.assertFalse((engine.parent/'__pycache__').exists())

if __name__=='__main__': unittest.main()
