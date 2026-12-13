#!/usr/bin/env python3
"""Collect PR/CI local-report work; never posts, repairs or marks reviews complete."""
import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


def atomic_json(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.monitor-',dir=path.parent)
    try:
        with os.fdopen(fd,'w') as stream: json.dump(data,stream,ensure_ascii=False,indent=2)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def weekly_status(home, now=None):
    now = now or datetime.now().astimezone()
    monday = (now - timedelta(days=now.weekday())).replace(hour=9, minute=0, second=0, microsecond=0)
    week = monday.date().isoformat()
    marker = Path(home) / '{{COMAD_STATE_REL}}/monitor/weekly-completed.json'
    prior = json.loads(marker.read_text()) if marker.is_file() else {}
    return {'week': week, 'due': now >= monday and prior.get('week') != week,
            'scheduled_local': monday.isoformat()}


def complete_weekly(home, week, report):
    home = Path(home).expanduser().resolve()
    current = weekly_status(home)
    if week != current['week'] or not current['due']:
        raise ValueError('week is not currently due')
    report = Path(report).expanduser().resolve()
    allowed = home / '{{COMAD_STATE_REL}}/reports/weekly'
    if not report.is_relative_to(allowed) or not report.is_file():
        raise ValueError('weekly report must exist under Astra reports/weekly')
    data = report.read_bytes()
    if not data.strip():raise ValueError('weekly report must not be empty')
    marker = home / '{{COMAD_STATE_REL}}/monitor/weekly-completed.json'
    if not marker.resolve().is_relative_to(home):raise ValueError('weekly marker leaves home')
    result = {'week':week,'report':str(report),'sha256':hashlib.sha256(data).hexdigest(),
              'completed_at':datetime.now(timezone.utc).isoformat()}
    atomic_json(marker,result)
    return result


def collect(home):
    home=Path(home).expanduser().resolve()
    state=home/'{{COMAD_STATE_REL}}/monitor'
    if not state.resolve().is_relative_to(home):raise ValueError('monitor state leaves home')
    config=json.loads((state/'config.json').read_text())
    repos=config.get('repos')
    if not isinstance(repos,list) or not 1<=len(repos)<=20 or any(not isinstance(r,str) or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',r) for r in repos):
        raise ValueError('explicit repository allowlist required')
    if config.get('mode')!='local_reports_only':raise ValueError('only local reports mode supported')
    result={'observed_at':datetime.now(timezone.utc).isoformat(),'repos':repos,'mode':'local_reports_only','work':{},'errors':{},'weekly':weekly_status(home)}
    for kind,relative in [('pr','comad-pr-review/scripts/review.py'),('ci','comad-ci-healer/scripts/healer.py')]:
        args=['python3',str(home/'skills'/relative),'poll']
        for repo in repos:args+=['--repo',repo]
        try:
            run=subprocess.run(args,capture_output=True,text=True,timeout=100)
            if run.returncode: result['errors'][kind]='poll failed; rerun the skill collector for details'
            else:result['work'][kind]=json.loads(run.stdout)
        except (OSError,ValueError,subprocess.TimeoutExpired):result['errors'][kind]='poll unavailable or invalid output'
    result['status']='partial' if result['errors'] else 'ok'
    result['report_path']=str(state/'latest.json')
    atomic_json(state/'latest.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home',default=os.environ.get('GEMINI_HOME',str(Path.home()/'.gemini')))
    parser.add_argument("--complete-weekly")
    parser.add_argument("--report")
    args=parser.parse_args()
    try:
        if args.complete_weekly:
            if not args.report:raise ValueError('--report is required')
            print(json.dumps(complete_weekly(args.home,args.complete_weekly,args.report),ensure_ascii=False,indent=2));return 0
        result=collect(args.home);print(json.dumps(result,ensure_ascii=False,indent=2))
        return 1 if result['errors'] else 0
    except (OSError,ValueError,TypeError) as error:parser.exit(1,f'Comad monitor: {error}\n')


if __name__=='__main__':raise SystemExit(main())
