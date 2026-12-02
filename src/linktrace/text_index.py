"""Deterministic local feature hashing for excerpt retrieval."""

import hashlib
import re

EMBEDDING_DIMENSIONS = 64


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


def embedding(text):
    vector = [0.0] * EMBEDDING_DIMENSIONS
    for word in tokens(text):
        fingerprint = hashlib.blake2b(word.encode(), digest_size=2).digest()
        vector[fingerprint[0] % EMBEDDING_DIMENSIONS] += 1.0 if fingerprint[1] & 1 else -1.0
    if not any(vector):
        vector[0] = 1.0
    return vector
