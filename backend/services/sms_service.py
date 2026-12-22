"""Delivers sign-in codes.

console - development only: the code is printed in the server terminal.
twilio  - sends a real SMS (needs a paid account; India may also require DLT registration).
"""
import requests
from flask import current_app

from utils.responses import ApiError


def send_code(phone, code):
    """Returns the delivery method used."""
    cfg = current_app.config
    if cfg["SMS_PROVIDER"] == "twilio":
        sid, token, sender = cfg["TWILIO_ACCOUNT_SID"], cfg["TWILIO_AUTH_TOKEN"], cfg["TWILIO_FROM"]
        if not (sid and token and sender):
            raise ApiError("sms_unavailable", 503)
        try:
            requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", auth=(sid, token),
                          data={"To": phone, "From": sender, "Body": f"{code} is your FitMatcher code."},
                          timeout=20).raise_for_status()
        except requests.RequestException:
            current_app.logger.warning("SMS delivery failed")
            raise ApiError("sms_unavailable", 503)
        return "sms"
    if cfg["APP_ENV"] == "production":
        # Never print sign-in codes on a live server.
        raise ApiError("sms_unavailable", 503)
    print(f"\n==============================\n  OTP for {phone}:  {code}\n==============================\n", flush=True)
    return "console"
