# Architecture
Static HTML/CSS/JS calls a Flask JSON API. Flask also serves the frontend locally.

- `routes/` HTTP and validation; `models/` SQL; `services/` images, Cloudinary, mail, translations.
- Sessions: signed token bound to a row in `auth_sessions`; the user id always comes from it.
- Images: validated with Pillow, re-encoded (metadata removed), served through short-lived signed
  URLs. Anyone holding such a URL can view that image until it expires (6 hours).
- Server messages are codes; the frontend translates them (`frontend/locales/`).

## Clothing analysis (`ai/`)
OpenCV background separation, k-means colour, edge-direction pattern test, silhouette-based category
guess, rule-based style. Predictions below 0.65 confidence are shown as uncertain.

## Mannequin (`frontend/js/mannequin.js`)
Plain WebGL, no libraries. Meshes are generated in code; a fabric patch is cropped from the item
photo in the browser, falling back to the detected colour. Needs CORS on `/api/media` when the
frontend is hosted separately (covered by `CORS_ORIGINS`). With Netlify, test this on the live site.

## Scoring
Weights are in `backend/scoring.json` (colour 35, style 25, pattern 15, occasion 15, balance 10).
Rules are in `ai/outfit_evaluator.py`. Same input gives the same score. Combinations are
(top x bottom, or dress) x shoes, up to 5000. Jackets and accessories are added in the builder.

## Adding a clothing model
Set `MODEL_PATH=/path/model.onnx` and install `onnxruntime`. Contract: input NCHW 224x224 with
ImageNet normalisation, one logit per label; `model.labels.json` beside it lists FitMatcher category
names in output order. This hook has not been run with a real model.
No model is bundled, so no model licence applies today. Before choosing one, check the licence of
both the weights and the training data (many fashion datasets, such as DeepFashion, restrict
commercial use). A small image classifier runs on CPU; larger vision-language models need
considerably more memory and a different pre-processing step.

## Adding a language
Add `frontend/locales/xx.json` with the same keys as `en.json`, then list it in
`backend/config.py` (`LANGUAGES`) and `frontend/js/language.js` (`LIST`). For right-to-left
languages also update the direction check in `language.js`.
