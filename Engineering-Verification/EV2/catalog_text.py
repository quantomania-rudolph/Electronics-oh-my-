"""Stable text keys and JSON encoding shared by catalog tools."""
from hashlib import sha256
import json
import unicodedata


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(payload):
    return sha256(canonical(payload).encode("utf-8")).hexdigest()


def token_key(token):
    return " ".join(unicodedata.normalize("NFC", token).casefold().split())
