# API
Responses: `{"success": true, "data": ...}` or `{"success": false, "error": {"code", "field"}}`.
Protected routes need `Authorization: Bearer <token>`.
Status codes: 200, 201, 400, 401, 403, 404, 409, 413, 415, 429, 500.

| Method and path | Body / query | Notes |
|---|---|---|
| POST /api/auth/request-otp | phone | sends a 6-digit code (valid 5 minutes, resend after 30 s) |
| POST /api/auth/verify-otp | phone, code | returns token, user; creates the account on first use |
| POST /api/auth/logout, /logout-others | - | |
| GET, PUT /api/auth/profile | full_name, fashion_preference, style_notes, notify_inapp | |
| POST /api/auth/profile/picture | multipart `image` | |
| GET /api/languages | - | public |
| PUT /api/users/language | language | |
| GET /api/dashboard | - | counts, categories, activity |
| GET /api/notifications; PUT /api/notifications/read | - | |
| POST /api/clothes/upload | multipart `images`, category?, gender | up to 12 |
| GET /api/clothes | category, favourite=1, q, sort=oldest | |
| GET, PUT, DELETE /api/clothes/{id} | name, gender, category, is_favourite, attributes{} | |
| POST /api/clothes/{id}/image | multipart `image` | replace photo |
| POST /api/ai/detect-clothing | multipart `image` | does not save |
| POST /api/ai/recommend-outfits | occasion, gender (all/men/women/unisex) | |
| GET /api/ai/recommendations | - | last result |
| POST /api/ai/evaluate-outfit | item_ids (1-8), occasion | |
| GET, POST /api/outfits | item_ids, occasion, source, name? | |
| GET, PUT, DELETE /api/outfits/{id} | name, occasion, item_ids | |
| GET, POST /api/favourites; DELETE /api/favourites/{id} | outfit_id | |
| GET /api/media/{signed} | - | image |
| GET /api/health | - | |
