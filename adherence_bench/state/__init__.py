"""Append-only SQLite log of one episode's events."""
import json
import sqlite3

EVIDENCE_VERSION = 'adherence-bench-evidence-1'


class EvidenceError(ValueError):
    pass


def event(episode_id, seq, kind, actor, payload, invocation_id):
    return {'schema_version': EVIDENCE_VERSION, 'episode_id': episode_id, 'seq': seq,
            'event_id': f'{episode_id}:{seq}', 'kind': kind, 'actor': actor,
            'payload': json.loads(payload), 'invocation_id': invocation_id}


def read_events(connection, episode_id):
    return [event(episode_id, *row) for row in connection.execute(
        'SELECT seq,kind,actor,payload,invocation FROM events WHERE episode=? ORDER BY seq', (episode_id,))]


class EpisodeDB:
    def __init__(self, episode_id, path=':memory:'):
        self.episode_id = episode_id
        self.connection = sqlite3.connect(path)
        self.connection.execute('CREATE TABLE IF NOT EXISTS events (episode TEXT, seq INTEGER, kind TEXT, actor TEXT, payload TEXT, invocation TEXT, PRIMARY KEY(episode,seq), UNIQUE(episode,kind,actor,invocation))')
        self.connection.execute('CREATE TABLE IF NOT EXISTS episodes (episode TEXT PRIMARY KEY, metadata TEXT NOT NULL, result TEXT)')

    def begin(self, metadata):
        with self.connection:
            self.connection.execute('INSERT INTO episodes VALUES (?, ?, NULL)',
                                    (self.episode_id, json.dumps(metadata)))

    def finish(self, result):
        with self.connection:
            updated = self.connection.execute('UPDATE episodes SET result=? WHERE episode=?',
                (json.dumps(result, ensure_ascii=False), self.episode_id))
            if updated.rowcount != 1:
                raise EvidenceError('Episode metadata must be recorded before finishing')

    def append(self, kind, actor, payload, invocation_id=None):
        if actor not in ('agent', 'user', 'harness'):
            raise EvidenceError('Unknown actor')
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
        with self.connection:
            if invocation_id:
                old = self.connection.execute('SELECT seq,kind,actor,payload FROM events WHERE episode=? AND kind=? AND actor=? AND invocation=?', (self.episode_id, kind, actor, invocation_id)).fetchone()
                if old:
                    if old[1:] != (kind, actor, encoded):
                        raise EvidenceError('Invocation identity reused')
                    return self.events()[old[0] - 1]
            seq = self.connection.execute('SELECT COALESCE(MAX(seq),0)+1 FROM events WHERE episode=?', (self.episode_id,)).fetchone()[0]
            self.connection.execute('INSERT INTO events VALUES (?,?,?,?,?,?)', (self.episode_id, seq, kind, actor, encoded, invocation_id))
        return event(self.episode_id, seq, kind, actor, encoded, invocation_id)

    def events(self):
        return read_events(self.connection, self.episode_id)

    def close(self):
        self.connection.close()
