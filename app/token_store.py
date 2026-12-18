"""Tiny REST client for Upstash Redis, used to persist the Gmail OAuth
token across serverless invocations (Vercel's /tmp resets on every
cold start, so the token can't live on disk there).

Supports both the native Vercel KV env var names and the plain Upstash
Marketplace integration names, since either may be present depending on
how the user connected the store.
"""
import os
import requests

_TIMEOUT = 10


def _base_url():
    return (
        os.environ.get("UPSTASH_REDIS_REST_URL")
        or os.environ.get("KV_REST_API_URL")
    )


def _token():
    return (
        os.environ.get("UPSTASH_REDIS_REST_TOKEN")
        or os.environ.get("KV_REST_API_TOKEN")
    )


def available():
    return bool(_base_url() and _token())


def _headers():
    return {"Authorization": f"Bearer {_token()}"}


def get(key):
    url = _base_url()
    if not url:
        return None
    try:
        resp = requests.get(f"{url}/get/{key}", headers=_headers(), timeout=_TIMEOUT)
        if resp.status_code != 200:
            return None
        return resp.json().get("result")
    except requests.RequestException:
        return None


def set(key, value):
    url = _base_url()
    if not url:
        return False
    try:
        resp = requests.post(
            f"{url}/set/{key}", headers=_headers(), data=value, timeout=_TIMEOUT
        )
        return resp.status_code == 200
    except requests.RequestException:
        return False


def delete(key):
    url = _base_url()
    if not url:
        return False
    try:
        resp = requests.post(f"{url}/del/{key}", headers=_headers(), timeout=_TIMEOUT)
        return resp.status_code == 200
    except requests.RequestException:
        return False
