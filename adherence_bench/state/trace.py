"""Read durable episode traces without opening them for writing or making model calls."""
import json
from pathlib import Path
import sqlite3

from . import EvidenceError, read_events

EPISODE_VERSION = 'adherence-bench.episode.v1'
NOT_A_TRACE = 'Expected an adherence-bench episode JSON or SQLite trace'


def load_episode(path):
    path = Path(path)
    with path.open('rb') as stream:
        sqlite = stream.read(16) == b'SQLite format 3\0'
    if not sqlite:
        raise EvidenceError(NOT_A_TRACE)
    connection = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        rows = connection.execute('SELECT episode,metadata,result FROM episodes').fetchall()
        if len(rows) != 1:
            raise EvidenceError('Expected a trace containing exactly one episode')
        episode_id, metadata, saved = rows[0]
        events = read_events(connection, episode_id)
        result = json.loads(saved) if saved else {
            **json.loads(metadata), 'execution_status': 'interrupted', 'grade_status': 'unscored',
            'grade': {'status': 'unscored', 'checks': []},
            'error': 'This trace has no completed episode result.',
            'conversation': [event['payload'] for event in events if event['kind'] == 'message']}
        if saved and result.get('events') != events:
            raise EvidenceError('Saved result disagrees with the SQLite event log')
        result.update(events=events, evidence=events)
    finally:
        connection.close()
    if not isinstance(result, dict) or result.get('schema_version') != EPISODE_VERSION:
        raise EvidenceError(NOT_A_TRACE)
    return result
