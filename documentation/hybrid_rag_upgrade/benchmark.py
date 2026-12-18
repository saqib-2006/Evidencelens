"""Compare exact cosine, lexical and RRF against the frozen real-PDF anchors."""
from pathlib import Path
import json
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
import psutil
from analyzer import Passage
from evaluate_analyzer_real import anchor_hit, prepare
from evaluate_semantics import Encoder
from hybrid_retrieval import fuse
from main import RetrievalRequest, retrieve

root = Path(sys.argv[1])
lab = Path(sys.argv[2])
manifest = json.loads(Path("analyzer_benchmark/held_out.json").read_text())
references = prepare(manifest, root, False)
encoder = Encoder(lab / "embedding", features=True)
results = []
index_ms = []
for document in manifest["documents"]:
    doc = references[document["id"]]
    start = perf_counter()
    matrix = np.concatenate([encoder.infer(doc["chunks"][i:i+32]) for i in range(0, len(doc["chunks"]), 32)])
    index_ms.append((perf_counter() - start) * 1000)
    for case in manifest["cases"]:
        if case["document"] != document["id"] or "counterfactual" in case:
            continue
        start = perf_counter()
        lexical = [p.chunk_index for p in retrieve(RetrievalRequest(question=case["claim"], chunks=doc["chunks"], chunk_pages=doc["chunk_pages"], limit=4))]
        lexical_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        dense = np.argsort(-(matrix @ encoder.infer([case["claim"]])[0]), kind="stable")[:4].tolist()
        dense_ms = (perf_counter() - start) * 1000
        gold = case["evidence"]
        positives = {i for i, (chunk, page) in enumerate(zip(doc["chunks"], doc["chunk_pages"], strict=True))
                     if any(anchor_hit(Passage(document_index=0, document=doc["name"], page=page, text=chunk), e) for e in gold)}
        for mode, ranked, ms in [("lexical", lexical, lexical_ms), ("vector", dense, dense_ms),
                                 ("hybrid", fuse(lexical, dense)[:4], lexical_ms+dense_ms)]:
            returned = set(ranked)
            # A relevant chunk must contain the exact labeled anchor on its labeled page.
            results.append(dict(id=case["id"], mode=mode, positives=len(positives),
                                hits=len(returned & positives), returned=len(returned),
                                first=next((rank for rank,i in enumerate(ranked,1) if i in positives),None),ms=ms))
output = dict(results=results, index_ms_per_pdf=index_ms,
              peak_working_set_mib=psutil.Process().memory_info().peak_wset/1048576)
Path(sys.argv[3]).write_text(json.dumps(output, indent=2))
