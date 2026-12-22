-- Mobile number sign-in, and keeping earlier clothes apart from the newest upload.
ALTER TABLE users ADD COLUMN phone VARCHAR(20);
CREATE UNIQUE INDEX idx_users_phone ON users (phone);
ALTER TABLE clothing_items ADD COLUMN is_archived SMALLINT NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS otp_codes (
  phone VARCHAR(20) PRIMARY KEY,
  code_hash CHAR(64) NOT NULL,
  expires_at BIGINT NOT NULL,
  sent_at BIGINT NOT NULL,
  attempts INT NOT NULL DEFAULT 0
);
