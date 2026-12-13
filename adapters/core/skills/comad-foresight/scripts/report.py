#!/usr/bin/env python3
"""Validate a foresight evidence pack and render its evidence appendix."""
import argparse
from datetime import date
import json
from pathlib import Path


def render(pack):
    date.fromisoformat(pack['as_of'])
    if not pack['topic'].strip() or not pack['sources']:
        raise ValueError('Topic and sources required')
    ids = set()
    lines = ['# Evidence appendix: ' + pack['topic'], '', 'As of ' + pack['as_of'], '']
    for source in pack['sources']:
        for key in ('id', 'title', 'url', 'published_at', 'observation'):
            if not isinstance(source.get(key), str) or not source[key].strip():
                raise ValueError('Source requires ' + key)
        if source['id'] in ids:
            raise ValueError('Duplicate source ID')
        ids.add(source['id'])
        if source['published_at'] != 'unknown':
            date.fromisoformat(source['published_at'])
        lines.extend(['## ' + source['id'] + ': ' + source['title'], '', source['url'], '', source['observation'], '', 'Published: ' + source['published_at'], ''])
    for index, prediction in enumerate(pack['predictions'], 1):
        for key in ('claim', 'deadline', 'confidence', 'test', 'invalidation', 'action'):
            if not isinstance(prediction.get(key), str) or not prediction[key].strip():
                raise ValueError('Prediction requires ' + key)
        date.fromisoformat(prediction['deadline'])
        if not prediction.get('source_ids') or not set(prediction['source_ids']) <= ids:
            raise ValueError('Prediction has missing/unknown sources')
        lines.extend(['## Prediction ' + str(index), '', prediction['claim'], ''])
        for key in ('deadline', 'confidence', 'test', 'invalidation', 'action'):
            lines.append('- ' + key + ': ' + prediction[key])
        lines.extend(['- Sources: ' + ', '.join(prediction['source_ids']), ''])
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = render(json.loads(args.pack.read_text()))
        with args.output.open('x') as target:
            target.write(result)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
