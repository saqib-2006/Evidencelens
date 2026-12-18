"""Optional local Qdrant index. SQLite remains authoritative."""
import hashlib
import json
import logging
import math
import os
from functools import lru_cache
from urllib.parse import quote
from uuid import NAMESPACE_URL, uuid5

import httpx

from ollama_settings import OLLAMA_BASE_URL

LOG = logging.getLogger(__name__)
MODEL = os.getenv("EVIDENCELENS_EMBED_MODEL", "all-minilm:l6-v2")
REVISION = os.getenv("EVIDENCELENS_EMBED_REVISION", MODEL)
BASE = os.getenv("EVIDENCELENS_QDRANT_URL", "").rstrip("/")
COLLECTION = quote(os.getenv("EVIDENCELENS_COLLECTION", "evidencelens_v1"), safe="")
MODE = os.getenv("EVIDENCELENS_RETRIEVAL", "lexical")
BATCH = max(1, min(128, int(os.getenv("EVIDENCELENS_EMBED_BATCH", "32"))))
EMBED_TIMEOUT = float(os.getenv("EVIDENCELENS_EMBED_TIMEOUT", "45"))


def fingerprint(chunks, pages):
    return hashlib.sha256(json.dumps([chunks, pages], ensure_ascii=False).encode()).hexdigest()


def fuse(*rankings, k=60):
    scores = {}
    for ranking in rankings:
        for rank, index in enumerate(dict.fromkeys(ranking), 1):
            scores[index] = scores.get(index, 0) + 1 / (k + rank)
    return sorted(scores, key=lambda index: (-scores[index], index))


def embed(client, texts):
    response = client.post(
        OLLAMA_BASE_URL + "/api/embed",
        json={"model": MODEL, "input": texts},
        timeout=httpx.Timeout(EMBED_TIMEOUT, connect=3.0),
    )
    response.raise_for_status()
    vectors = response.json()["embeddings"]
    if len(vectors) != len(texts) or any(not v or not all(math.isfinite(x) for x in v) for v in vectors):
        raise ValueError("Invalid embedding batch")
    return vectors


@lru_cache(maxsize=64)
def query_embedding(question):
    with httpx.Client(timeout=12, trust_env=False) as client:
        prefix = os.getenv("EVIDENCELENS_QUERY_PREFIX", "")
        return embed(client, [prefix + question])[0]


def scope(user, document, checksum):
    return {"must": [{"key": key, "match": {"value": value}} for key, value in {
        "user_id": user, "document_id": document, "checksum": checksum,
        "revision": REVISION, "schema": 1,
    }.items()]}


def index(client, user, document, chunks, pages, dimensions):
    endpoint = BASE + "/collections/" + COLLECTION
    meta = client.get(endpoint)
    if meta.status_code == 404:
        created = client.put(endpoint, json={"vectors": {"size": dimensions, "distance": "Cosine"}})
        if not created.is_success:
            client.get(endpoint).raise_for_status()
    else:
        meta.raise_for_status()
    checksum = fingerprint(chunks, pages)
    filters = scope(user, document, checksum)
    # Count with the same ownership and revision filters used for search.
    count = client.post(endpoint + "/points/count", json={"filter": filters, "exact": True})
    count.raise_for_status()
    if count.json()["result"]["count"] != len(chunks):
        for start in range(0, len(chunks), BATCH):
            vectors = embed(client, chunks[start:start+BATCH])
            points = []
            for offset, vector in enumerate(vectors, start):
                if len(vector) != dimensions:
                    raise ValueError("Embedding dimension changed")
                points.append({
                    "id": str(uuid5(NAMESPACE_URL, json.dumps([user, document, checksum, REVISION, offset]))),
                    "vector": vector,
                    "payload": {"user_id": user, "document_id": document, "checksum": checksum,
                                "revision": REVISION, "schema": 1, "chunk_index": offset, "page": pages[offset]},
                })
            client.put(endpoint + "/points", params={"wait": "true"}, json={"points": points}).raise_for_status()
    return endpoint, filters


def semantic_ranks(user, document, chunks, pages, question, limit):
    if not BASE or MODE not in {"vector", "hybrid"}:
        return None
    if not chunks:
        return []
    try:
        vector = query_embedding(question)
        with httpx.Client(timeout=12, trust_env=False) as client:
            endpoint, filters = index(client, user, document, chunks, pages, len(vector))
            response = client.post(endpoint + "/points/query", json={
                "query": vector, "filter": filters, "limit": limit, "with_payload": True,
            })
            response.raise_for_status()
            required = {entry["key"]: entry["match"]["value"] for entry in filters["must"]}
            candidates = []
            for point in response.json()["result"]["points"]:
                payload = point["payload"]
                offset = payload["chunk_index"]
                if all(payload.get(k) == v for k, v in required.items()) and type(offset) is int and 0 <= offset < len(chunks):
                    candidates.append(offset)
            return list(dict.fromkeys(candidates))
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        LOG.warning("Vector retrieval unavailable; using lexical (%s)", type(error).__name__)
        return None

def index_after_upload(user, document, chunks, pages):
    """Best-effort indexing after SQLite commits; query and CLI can retry."""
    if not BASE or MODE not in {"vector", "hybrid"} or not chunks:
        return
    try:
        with httpx.Client(timeout=12, trust_env=False) as client:
            dimensions = len(embed(client, [chunks[0]])[0])
            index(client, user, document, chunks, pages, dimensions)
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        LOG.warning("Background vector indexing deferred (%s)", type(error).__name__)
