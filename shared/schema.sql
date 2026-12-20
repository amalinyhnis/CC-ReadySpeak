-- ReadyTalk shared schema (MySQL). Matches module4_feedback/app/models.py.
-- Run once on an empty database:  mysql -u USER -p readytalk < shared/schema.sql
-- The app also creates these tables by itself on start (SQLAlchemy create_all).

CREATE TABLE IF NOT EXISTS users (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  name           VARCHAR(100) NOT NULL,
  email          VARCHAR(254) NULL UNIQUE,
  password_hash  VARCHAR(255) NULL,    -- "salt$hash", never the password itself
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sessions (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  user_id         INT NOT NULL,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  duration_s      FLOAT NULL,
  target_time_s   FLOAT NULL,
  recording_path  VARCHAR(500) NULL,   -- path only; the video stays on disk
  readiness       FLOAT NULL,          -- 0-100
  INDEX ix_sessions_user_id (user_id),
  CONSTRAINT fk_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS measurements (   -- filled by Module 2
  session_id         INT PRIMARY KEY,
  wpm                FLOAT NULL,
  pause_count        INT NULL,
  avg_pause_s        FLOAT NULL,
  filler_per_min     FLOAT NULL,
  facing_ratio       FLOAT NULL,   -- 0-1
  posture_stability  FLOAT NULL,   -- 0-1
  CONSTRAINT fk_measurements_session FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS scores (         -- filled by Module 3
  id           INT AUTO_INCREMENT PRIMARY KEY,
  session_id   INT NOT NULL,
  skill        VARCHAR(30) NOT NULL,   -- pace, fillers, pauses, eye_contact, posture
  grade        VARCHAR(50) NOT NULL,
  score        FLOAT NOT NULL,         -- 0-100
  rules_fired  JSON NULL,
  INDEX ix_scores_session_id (session_id),
  CONSTRAINT fk_scores_session FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS feedback (       -- filled by Module 4
  session_id  INT PRIMARY KEY,
  summary     TEXT NOT NULL,
  tips        JSON NULL,
  source      VARCHAR(20) NOT NULL,    -- gemini or template
  CONSTRAINT fk_feedback_session FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
);
