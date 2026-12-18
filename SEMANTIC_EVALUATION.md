# Semantic verification lab

The app uses its existing local Ollama verifier. The optional research harness compares the current rules, Ollama, quantized CPU DeBERTa NLI, and a rules-plus-NLI hybrid. The hybrid accepts a decisive rule result first and otherwise uses NLI at confidence 0.85. Neither ONNX model is an application dependency.

On Windows, install the experiment packages in a separate directory. The tested interpreter was Python 3.14.5.

```powershell
python -m pip install --only-binary=:all: --target .\semantic-packages onnxruntime==1.32.0 tokenizers==0.22.2 psutil==7.2.2
$env:PYTHONPATH = (Resolve-Path .\semantic-packages).Path
```

The original install selected tokenizers 1.0.0, which lacks the API used by the harness. Pinning 0.22.2 resolved it. The quantized graphs run on the ONNX Runtime CPU provider.

Prepare a data directory with the following files.

| Local path | Source |
| --- | --- |
| rfc9112.txt | [RFC 9112 text](https://www.rfc-editor.org/rfc/rfc9112.txt) |
| rfc9000.txt | [RFC 9000 text](https://www.rfc-editor.org/rfc/rfc9000.txt) |
| model/config.json, model/tokenizer.json, model/model_quint8_avx2.onnx | [DeBERTa NLI revision fa280487](https://huggingface.co/cross-encoder/nli-deberta-v3-small/tree/fa2804872c3b4bd748f38c0185cc85775361e735) |
| embedding/tokenizer.json, embedding/model_quint8_avx2.onnx | [MiniLM revision 1110a243](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) |

The model ONNX files are under their respective source repositories' onnx directories. The local layout uses the filenames above. To compare against Ollama, start a local CPU server with Qwen3:4B and set EVIDENCELENS_OLLAMA_URL to its loopback address.

```powershell
python evaluate_semantics.py --root .\semantic-data --split development --output development.json
python evaluate_semantics.py --root .\semantic-data --split evaluation --output evaluation.json
```

Pass `--skip-ollama` for a faster ONNX and rules comparison. The report retains the manifest hash, verified excerpts, retrieved paragraph indexes, per-case verdicts, confusion matrices, citation counts and classifier timing. The evaluation set was frozen before the scope guard was tested. Labels were assigned manually by comparing each claim to its designated paragraph. The two RFCs are document-disjoint. The small evaluation set has no independent second annotator and covers selected standards language. RFC paragraphs in this experiment do not have PDF page numbers.

Lexical, dense, hybrid and NLI reranking are scored at four passages. Context expansion is an explicit wider-budget ablation with up to 12 paragraphs. Full evidence-driven classification uses four lexical passages for every automatic condition to isolate classifier behavior. Verified passages measure classification separately from retrieval. The thresholds are fixed for this experiment.
