#!/usr/bin/env python3
"""Read-only capability inventory. Availability is not an outcome score."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tomllib


def read_json(path, default):
    return json.loads(path.read_text()) if path.is_file() else default


def status(home):
    home = Path(home).expanduser().resolve()
    state = home / '{{COMAD_STATE_REL}}'
    result = {'schema_version': 1, 'observed_at': datetime.now(timezone.utc).isoformat(),
              'home': str(home), 'quality_score': None,
              'quality_note': 'Installed capabilities and local records are activity evidence, not proof of better task outcomes.'}
    skill_root = (home/'config/plugins/comad-world/skills') if (home/'config/plugins/comad-world/skills').is_dir() else (home/'skills')
    result['skills'] = sorted(p.parent.name for p in skill_root.glob('*/SKILL.md')
                              if p.parent.name.startswith('comad-') or p.parent.name in {'harness-report','prompt-enhancer'})
    result['commands'] = {name: shutil.which(name) is not None for name in ['python3','git','gh','ffmpeg','ffprobe','gemini']}
    result['hooks'] = {'desktop_dispatch': 'not authenticated by local handler logs', 'observations': {}}
    for event in ['SessionStart','Stop']:
        data=read_json(state/'observations'/f'{event}.json',{})
        result['hooks']['observations'][event] = {key:data.get(key) for key in ['observed_at','source','context_returned']} if data else None
    for label, file in [('base','config.toml'),('astra_profile','astra.config.toml')]:
        path=home/file
        config=tomllib.loads(path.read_text()) if path.is_file() else {}
        result['hooks'][label+'_trust_entry_count']=len(config.get('hooks',{}).get('state',{}))
    result['hooks']['trust_note']='Entry counts only; exact hook hashes and active app configuration must be checked in Codex /hooks.'
    result['activity']={'pending_records':len(list((state/'pending').glob('*.json'))),
                        'dream_reports':len(list((state/'dream-reports').glob('*.json'))),
                        'fts_cache_files':sum(not p.name.endswith('-knowledge.sqlite') for p in (state/'memory-index').glob('*.sqlite')),
                        'knowledge_cache_files':len(list((state/'memory-index').glob('*-knowledge.sqlite')))}
    result['automations'] = []
    for path in sorted((home/'automations').glob('*/automation.toml')):
        data=tomllib.loads(path.read_text())
        if 'comad' in data.get('name','').lower():
            result['automations'].append({k:data.get(k) for k in ['id','name','status','kind']})
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home',default=os.environ.get('GEMINI_HOME',str(Path.home()/'.gemini')))
    args=parser.parse_args()
    try: print(json.dumps(status(args.home),ensure_ascii=False,indent=2))
    except (OSError,ValueError,TypeError) as error: parser.exit(1,f'Comad status unavailable: {error}\n')


if __name__=='__main__':main()
