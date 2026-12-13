CREATE DATABASE IF NOT EXISTS keylog CHARACTER SET utf8mb4;
USE keylog;

CREATE TABLE IF NOT EXISTS sessions (
  session_id   CHAR(36) PRIMARY KEY,
  created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  submitted_at TIMESTAMP NULL,
  user_agent   VARCHAR(255),
  final_code   MEDIUMTEXT
);

-- One row per editor change (keystroke, paste, delete, undo...).
CREATE TABLE IF NOT EXISTS events (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  session_id CHAR(36) NOT NULL,
  seq        INT NOT NULL,          -- order within the session
  t_ms       INT NOT NULL,          -- ms since the page was opened
  from_line  INT NOT NULL,
  from_ch    INT NOT NULL,
  to_line    INT NOT NULL,
  to_ch      INT NOT NULL,
  inserted   MEDIUMTEXT,            -- text added at that range
  removed    MEDIUMTEXT,            -- text that was replaced/deleted
  origin     VARCHAR(32),           -- +input, +delete, paste, undo, ...
  FOREIGN KEY (session_id) REFERENCES sessions(session_id),
  INDEX (session_id, seq)
);
