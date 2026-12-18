"""Resume-safe indexing of saved documents, using a read-only SQLite connection."""
import sqlite3
import json
from pathlib import Path
import sys

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from auth import DATABASE
from hybrid_retrieval import BASE, embed, index

if not BASE:
    raise SystemExit("Set EVIDENCELENS_QDRANT_URL before starting migration.")
db_uri = Path(DATABASE).resolve().as_uri() + "?mode=ro"
with sqlite3.connect(db_uri, uri=True) as db, httpx.Client(timeout=20, trust_env=False) as client:
    dimensions = len(embed(client, ["dimension probe"])[0])
    total = db.execute("SELECT count(*) FROM documents").fetchone()[0]
    failed = 0
    for i, (doc, owner, chunks, pages) in enumerate(
        db.execute("SELECT id,user_id,chunks,chunk_pages FROM documents ORDER BY rowid"), 1
    ):
        try:
            index(client, owner, doc, json.loads(chunks), json.loads(pages), dimensions)
            print(f"{i}/{total} ready", flush=True)
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            failed += 1
            print(f"{i}/{total} failed: {type(error).__name__}", flush=True)
    sys.exit(bool(failed))
