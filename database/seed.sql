-- DEMONSTRATION DATA ONLY. Not real user data. Never load this in production.
-- The account below cannot log in (invalid password hash) until you reset its password.
INSERT INTO users (full_name, email, password_hash, language, is_verified)
VALUES ('Demo User (sample data)', 'demo@example.invalid', '!disabled', 'en', 1);
INSERT INTO user_preferences (user_id, style_notes)
SELECT id, 'DEMO DATA' FROM users WHERE email='demo@example.invalid';
