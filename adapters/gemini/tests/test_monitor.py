import importlib.util
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import tempfile
import json
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('monitor_test',ROOT/'skills/harness-report/scripts/monitor.py')
monitor=importlib.util.module_from_spec(spec);spec.loader.exec_module(monitor)

class MonitorTests(unittest.TestCase):
    def test_weekly_once_after_monday_nine(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp);marker=home/'.comad/gemini/monitor/weekly-completed.json';marker.parent.mkdir(parents=True)
            early=datetime(2026,9,7,8,59,tzinfo=timezone.utc)
            self.assertFalse(monitor.weekly_status(home,early)['due'])
            late=datetime(2026,9,10,10,tzinfo=timezone.utc)
            self.assertTrue(monitor.weekly_status(home,late)['due'])
            marker.write_text(json.dumps({'week':'2026-09-07'}))
            self.assertFalse(monitor.weekly_status(home,late)['due'])
    def test_partial_poll_is_not_reported_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp).resolve();state=home/'.comad/gemini/monitor';state.mkdir(parents=True)
            (state/'config.json').write_text(json.dumps({'repos':['owner/repo'],'mode':'local_reports_only'}))
            with patch.object(monitor.subprocess,'run',side_effect=[SimpleNamespace(returncode=0,stdout='[]'),SimpleNamespace(returncode=1,stdout='')]):
                result=monitor.collect(home)
            self.assertEqual(result['status'],'partial');self.assertIn('ci',result['errors'])
            self.assertEqual(json.loads((state/'latest.json').read_text())['status'],'partial')
    def test_external_post_mode_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp).resolve();state=home/'.comad/gemini/monitor';state.mkdir(parents=True)
            (state/'config.json').write_text(json.dumps({'repos':['owner/repo'],'mode':'post'}))
            with self.assertRaises(ValueError):monitor.collect(home)

if __name__=='__main__':unittest.main()
