
"""FitMatcher server. `python app.py` runs it; `python app.py migrate` only migrates."""
import io, os, sys

from flask import Flask, request, send_file, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from config import ROOT, load_config
from extensions import close_db, migrate
from routes import ai, auth, clothes, favourites, languages, outfits, users, virtual_tryon
from services import cutout_service, image_service
from utils.responses import ApiError, fail
from utils.security import unsign

FRONTEND = ROOT / "frontend"


def create_app(overrides=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(load_config(overrides))
    app.url_map.strict_slashes = False

    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    migrate(app.config["DATABASE_URL"])
    app.teardown_appcontext(close_db)

    for module in (auth, languages, users, clothes, ai, outfits, favourites, virtual_tryon):
        app.register_blueprint(module.bp)

    @app.get("/api/health")
    def health():
        return {"success": True, "data": {"status": "ok"}}

    @app.get("/api/media/<token>")
    def media(token):
        data = unsign(token, "media")
        if not data:
            raise ApiError("not_found", 404)
        response = send_file(io.BytesIO(image_service.load(data["ref"])), mimetype="image/jpeg")
        response.headers["Cache-Control"] = "private, max-age=3600"
        return response

    @app.get("/api/cutout/<token>")
    def cutout(token):
        data = unsign(token, "cutout")
        if not data:
            raise ApiError("not_found", 404)
        response = send_file(io.BytesIO(cutout_service.get(data["ref"])), mimetype="image/png")
        response.headers["Cache-Control"] = "private, max-age=3600"
        return response

    @app.get("/")
    @app.get("/<path:path>")
    def frontend(path="index.html"):
        if path.startswith("api/"):
            raise ApiError("not_found", 404)
        return send_from_directory(FRONTEND, path)

    @app.before_request
    def preflight():
        if request.method == "OPTIONS":
            return app.make_default_options_response()

    @app.after_request
    def headers(response):
        origin = request.headers.get("Origin")
        if origin and origin in app.config["CORS_ORIGINS"]:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response.headers["Vary"] = "Origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.errorhandler(ApiError)
    def api_error(e):
        return fail(e.code, e.status, e.field)

    @app.errorhandler(HTTPException)
    def http_error(e):
        codes = {404: "not_found", 405: "invalid_request", 413: "file_too_large"}
        return fail(codes.get(e.code, "invalid_request"), e.code)

    @app.errorhandler(Exception)
    def crash(e):
        app.logger.exception("Unhandled error")
        return fail("server_error", 500)

    return app


if __name__ == "__main__":
    application = create_app()
    if "migrate" in sys.argv:
        print("Database is up to date.")
    else:
        application.run(host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "5000")))

