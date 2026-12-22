# FitMatcher
Outfit Matching & Styling: a virtual wardrobe that analyses clothing photos, ranks outfit
combinations, rates the outfits you build and previews them on a 3D mannequin. 12 languages.

## Quick start (Hinglish)
1. Python 3.10 ya usse naya install karein (Windows me "Add Python to PATH" tick karein).
2. Zip ko extract karein.
3. Windows: `start-windows.bat` par double click. Mac/Linux: `sh start-mac-linux.sh`.
4. Pehli baar packages download honge (internet chahiye). Phir browser me http://localhost:5000 kholein.

HTML file ko seedha double click karke mat kholiye; server chalna zaroori hai.
MySQL ke bina bhi chalega (SQLite apne aap banta hai).

## What was tested, and what was not
**Tested:** 23 automated tests, and a Chromium run of mobile + OTP sign-in, language selection, upload,
wardrobe editing, matching, builder, favourites, profile, settings, language switching,
new set / Old folder, 360px / 820px layouts, and the 3D mannequin (rotate, zoom, pinch;
software-rendered WebGL). All on SQLite with local image storage,
using simple drawn garment images.

**Not tested** (needs services or data that were not available):
- A real MySQL server (schema and driver code are included).
- A real Cloudinary account, SMS provider (for real OTP messages), Netlify or backend hosting.
- Real clothing photographs, Windows, Safari, Firefox, or physical phones.
- An ONNX clothing model (none is bundled).

## Differences from the original specification
| Asked | Delivered | Why |
|---|---|---|
| Flask SQLAlchemy, Flask-Migrate | Parameterised SQL layer + migration runner (`extensions.py`) | Packages were unavailable in the build environment |
| Flask-JWT-Extended, Flask-CORS | PyJWT with revocable database sessions; small CORS handler | Same |
| Pretrained clothing model | Silhouette/colour/texture rules; optional ONNX hook | No model available; **category and style are estimates** |
| 14 tables | The 14 plus `auth_sessions` and `schema_migrations` | Needed for logout/revocation and migrations |
| Reviewed translations | Machine-drafted for 11 languages | **Have a native speaker review them before launch** |

## Known limitations
- The mannequin is an illustration. The garment shape comes from its category; colour and fabric are
  sampled from the photo. Logos, collars, pockets and fit of the real garment are not reproduced.
  Accessories are not shown.
- Detection works best with one garment on a plain, contrasting background. Uncertain results are
  labelled and users can correct them. Floral and geometric prints are usually reported as "printed".
- Texture is only a rough smooth/textured guess.
- Terms and conditions text is a short placeholder-level statement; get proper legal text and a
  privacy policy before public use. There is no self-service account deletion screen.
- Rate limiting is kept in memory, per server process.

## Folders
`frontend/` HTML, CSS, JS, locales, logo · `backend/` Flask API · `database/` schema and demo seed ·
`docs/` architecture, API, installation and deployment.
