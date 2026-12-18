-- 本地试验账本。双向引用使用不变的业务 ID，正文和完整证据不在这里重复维护。
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS questions (
  id TEXT PRIMARY KEY NOT NULL,
  title TEXT NOT NULL,
  origin TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('open','researching','answered','reopened')),
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY NOT NULL,
  question_id TEXT NOT NULL REFERENCES questions(id),
  title TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('todo','doing','blocked','done')),
  next_action TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS experiments (
  id TEXT PRIMARY KEY NOT NULL,
  question_id TEXT NOT NULL REFERENCES questions(id),
  hypothesis TEXT NOT NULL,
  method TEXT NOT NULL,
  observations TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('planned','running','observed','inconclusive')),
  evidence_ref TEXT,
  recorded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS posts (
  id TEXT PRIMARY KEY NOT NULL,
  question_id TEXT NOT NULL REFERENCES questions(id),
  experiment_id TEXT NOT NULL REFERENCES experiments(id),
  card_ref TEXT NOT NULL,
  draft_path TEXT NOT NULL UNIQUE,
  content_hash TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL CHECK (status IN ('draft','review','uncertain','published','withdrawn')),
  remote_ref TEXT UNIQUE,
  published_at TEXT,
  created_at TEXT NOT NULL,
  CHECK ((status = 'published' AND remote_ref IS NOT NULL AND published_at IS NOT NULL)
    OR (status <> 'published' AND published_at IS NULL))
);
CREATE TABLE IF NOT EXISTS metrics (
  id TEXT PRIMARY KEY NOT NULL,
  post_id TEXT NOT NULL REFERENCES posts(id),
  measured_at TEXT NOT NULL,
  reproductions INTEGER CHECK (reproductions >= 0),
  solved INTEGER CHECK (solved >= 0),
  failed INTEGER CHECK (failed >= 0),
  saves INTEGER CHECK (saves >= 0),
  shares INTEGER CHECK (shares >= 0),
  impressions INTEGER CHECK (impressions >= 0),
  likes INTEGER CHECK (likes >= 0),
  source TEXT NOT NULL,
  UNIQUE(post_id, measured_at)
);
CREATE TABLE IF NOT EXISTS feedback (
  id TEXT PRIMARY KEY NOT NULL,
  question_id TEXT NOT NULL REFERENCES questions(id),
  post_id TEXT REFERENCES posts(id),
  experiment_id TEXT REFERENCES experiments(id),
  kind TEXT NOT NULL CHECK (kind IN ('reproduction','reader','correction','question')),
  summary TEXT NOT NULL,
  decision TEXT NOT NULL,
  recorded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY NOT NULL,
  task_id TEXT NOT NULL REFERENCES tasks(id),
  experiment_id TEXT REFERENCES experiments(id),
  outcome TEXT NOT NULL CHECK (outcome IN ('ok','failed','partial')),
  summary TEXT NOT NULL,
  recorded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS costs (
  id TEXT PRIMARY KEY NOT NULL,
  run_id TEXT NOT NULL REFERENCES runs(id),
  category TEXT NOT NULL,
  amount REAL CHECK (amount >= 0),
  currency TEXT NOT NULL,
  source TEXT NOT NULL,
  recorded_at TEXT NOT NULL
);
