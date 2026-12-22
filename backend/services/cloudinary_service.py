"""Cloudinary over its REST API (signed requests). Assets use the 'authenticated' type."""
import base64, hashlib, hmac, os, time

import requests


def _env():
    values = [os.getenv(f"CLOUDINARY_{k}", "") for k in ("CLOUD_NAME", "API_KEY", "API_SECRET")]
    if not all(values):
        raise RuntimeError("Cloudinary credentials are missing")
    return values


def signature(params, secret):
    joined = "&".join(f"{k}={params[k]}" for k in sorted(params))
    return hashlib.sha1((joined + secret).encode()).hexdigest()


def upload(data, public_id):
    cloud, key, secret = _env()
    params = {"public_id": public_id, "timestamp": int(time.time()), "type": "authenticated"}
    form = {**params, "api_key": key, "signature": signature(params, secret)}
    res = requests.post(f"https://api.cloudinary.com/v1_1/{cloud}/image/upload",
                        data=form, files={"file": ("image.jpg", data, "image/jpeg")}, timeout=30)
    res.raise_for_status()
    return public_id


def delete(public_id):
    cloud, key, secret = _env()
    params = {"public_id": public_id, "timestamp": int(time.time()), "type": "authenticated"}
    requests.post(f"https://api.cloudinary.com/v1_1/{cloud}/image/destroy",
                  data={**params, "api_key": key, "signature": signature(params, secret)},
                  timeout=30).raise_for_status()


def url(public_id):
    cloud, _key, secret = _env()
    digest = hashlib.sha1((f"{public_id}.jpg" + secret).encode()).digest()
    sig = base64.urlsafe_b64encode(digest).decode()[:8]
    return f"https://res.cloudinary.com/{cloud}/image/authenticated/s--{sig}--/{public_id}.jpg"


def fetch(public_id):
    res = requests.get(url(public_id), timeout=30)
    res.raise_for_status()
    return res.content
