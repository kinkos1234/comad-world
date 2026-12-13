import importlib.util
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1] / 'skills'


def module(skill, filename):
    spec = importlib.util.spec_from_file_location(filename, ROOT / skill / 'scripts' / (filename + '.py'))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


brand = module('comad-brand-factory', 'brand_package')
sound = module('comad-sound', 'catalog')
foresight = module('comad-foresight', 'report')


class CreativeCompletionTests(unittest.TestCase):
    def test_brand_requires_current_asset_reviews_and_deterministic_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / 'brand'
            brand.scaffold(root)
            asset = root / 'deliverables' / 'logo.svg'
            asset.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><circle cx="10" cy="10" r="8"/></svg>')
            output = Path(directory).resolve() / 'kit.zip'
            with self.assertRaises(ValueError):
                brand.package(root, output)
            records = {'assets': [{'path': 'logo.svg', 'sha256': brand.digest(asset), 'qa': 'PASS', 'taste': 'PASS', 'evidence': 'Fixture review record', 'usage': 'Logo'}]}
            (root / 'brand-qa.json').write_text(json.dumps(records))
            result = brand.package(root, output)
            second = Path(directory).resolve() / 'kit-2.zip'
            self.assertEqual(result['sha256'], brand.package(root, second)['sha256'])
            with zipfile.ZipFile(output) as archive:
                manifest = json.loads(archive.read('MANIFEST.json'))
                self.assertEqual(manifest['assets'][0]['sha256'], brand.digest(asset))
                self.assertEqual(archive.read('logo.svg'), asset.read_bytes())
            asset.write_text('changed')
            with self.assertRaises(ValueError):
                brand.package(root, Path(directory).resolve() / 'stale.zip')

    def test_brand_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / 'brand'
            brand.scaffold(root)
            outside = Path(directory).resolve() / 'private'
            outside.write_text('outside')
            (root / 'deliverables' / 'link').symlink_to(outside)
            with self.assertRaises(ValueError):
                brand.package(root, Path(directory).resolve() / 'kit.zip')

    def test_scaffold_rejects_symlink_components_before_writing(self):
        for target in ('root', 'ancestor', 'assets', 'assets/images', 'deliverables',
                       'brief.md', 'brand-dna.md', 'DESIGN.md', 'brand-qa.json'):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as directory:
                base = Path(directory).resolve()
                outside = base / 'outside'
                outside.mkdir()
                root = base / 'brand'
                if target == 'root':
                    root.symlink_to(outside, target_is_directory=True)
                elif target == 'ancestor':
                    (base / 'link').symlink_to(outside, target_is_directory=True)
                    root = base / 'link' / 'brand'
                else:
                    root.mkdir()
                    link = root / target
                    link.parent.mkdir(parents=True, exist_ok=True)
                    link.symlink_to(outside / 'untouched')
                with self.assertRaises(ValueError):
                    brand.scaffold(root)
                self.assertEqual(list(outside.iterdir()), [])
                if target not in ('root', 'ancestor', 'brief.md'):
                    self.assertFalse((root / 'brief.md').exists())

    def test_sound_provenance_filters_and_foreign_catalog_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            db = root / 'catalog.db'
            for index, attr in enumerate((0, 1)):
                audio = root / (str(index) + '.wav')
                with wave.open(str(audio), 'wb') as fixture:
                    fixture.setparams((1, 2, 8000, 0, 'NONE', 'not compressed'))
                    fixture.writeframes(b'\0\0' * (8000 * (index + 1)))
                record = dict(kind='sfx', title='Soft Click', artist='Test artist', source='fixture', source_url='https://example.test/audio', license='CC0' if not attr else 'CC-BY-4.0', attribution_required=attr, mood_tags='soft', scene_tags='ui')
                sound.register(db, audio, record)
            rows = sound.query(db, kind='sfx', term='soft ui', max_dur=1.5, no_attr=True)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['source_url'], 'https://example.test/audio')
            self.assertEqual(rows[0]['license'], 'CC0')
            self.assertEqual(len(rows[0]['sha256']), 64)
            before = db.read_bytes()
            self.assertEqual(sound.query(db, term="' OR 1=1 --"), [])
            self.assertEqual(db.read_bytes(), before)
            foreign = root / 'foreign.db'
            with closing(sqlite3.connect(foreign)) as connection, connection:
                connection.execute('CREATE TABLE marker (value TEXT)')
            before = foreign.read_bytes()
            with self.assertRaises(ValueError):
                sound.register(foreign, audio, record)
            self.assertEqual(foreign.read_bytes(), before)
            record.pop('license')
            with self.assertRaises(ValueError):
                sound.register(db, audio, record)

    def test_foresight_unknown_source_rejected(self):
        pack = dict(topic='Fixture', as_of='2026-09-10', sources=[dict(id='s1', title='Test', url='local.md', published_at='unknown', observation='Observed')], predictions=[dict(claim='Conditional event', deadline='2026-12-31', confidence='low', source_ids=['s1'], test='Measure event', invalidation='Event absent', action='Monitor')])
        self.assertIn('Conditional event', foresight.render(pack))
        pack['predictions'][0]['source_ids'] = ['missing']
        with self.assertRaises(ValueError):
            foresight.render(pack)


if __name__ == '__main__':
    unittest.main()
