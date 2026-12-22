# Installation and deployment

## Local
    cd FitMatcher/backend
    python -m venv .venv
    .venv\Scripts\activate          # Windows
    source .venv/bin/activate       # Mac/Linux
    pip install -r requirements.txt
    python app.py                   # http://localhost:5000
No configuration is needed locally. Data is kept in `backend/instance/`.
Sign-in codes (OTP) are printed in the terminal where the server runs (`SMS_PROVIDER=console`, development only). For real SMS set `SMS_PROVIDER=twilio` and the TWILIO values in `.env`.

## Tests
    pip install -r requirements-dev.txt
    python -m pytest tests

## MySQL
    CREATE DATABASE fitmatcher CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
Copy `.env.example` to `.env`, set `DATABASE_URL=mysql://user:password@localhost:3306/fitmatcher`,
then `python app.py migrate`. URL-encode special characters in the password.
Use `database/schema.sql` through the migrate command, not both ways on one database.
`database/seed.sql` is optional demonstration data; never load it in production.
The driver does not configure TLS options; check your provider's requirements.

## Production
1. **Database:** managed MySQL 8 (for example Aiven, Railway, AWS RDS).
2. **Images:** create a Cloudinary account; set `STORAGE=cloudinary` and the three keys.
3. **Backend** (Render, Railway or a VPS): deploy the whole repository.
   Install `pip install -r backend/requirements.txt`; start `cd backend && gunicorn wsgi:app`.
   Set `APP_ENV=production`, `SECRET_KEY`, `DATABASE_URL`, `FRONTEND_URL`, `CORS_ORIGINS`,
   `TRUST_PROXY=1`, and the SMS provider values.
4. **Frontend:** set `API_BASE` in `frontend/js/config.js` to the backend URL (https), then deploy
   to Netlify (`netlify.toml` publishes `frontend/`). `CORS_ORIGINS` and `FRONTEND_URL` must be the
   Netlify URL.
5. Check `/api/health`, then register, upload and match once.

Free tiers change often and may sleep, expire or limit storage; check current pricing.
Alternatives: any Python host, any MySQL host, any SMS provider.

## Common problems
| Problem | Fix |
|---|---|
| `python` not found | Reinstall Python with "Add to PATH" |
| Port 5000 busy (common on Mac) | Run with `PORT=5001 python app.py`, set `FRONTEND_URL` to match |
| Blank page from double-clicking HTML | Start the server and use http://localhost:5000 |
| "Cannot reach the server" on Netlify | Check `API_BASE` and `CORS_ORIGINS` |
| `SECRET_KEY must be set` | Set it when `APP_ENV=production` |
