from pathlib import Path
prefix=Path(__file__).with_name("benchmark_extended.py").read_text().split('out=root/"outputs/minilm-rerank"')[0]
exec(compile(prefix,"<benchmark methods>","exec"))
out=root/"outputs/minilm-rerank"
variants=["weighted-2","weighted-4"]
d=json.loads((out/"development_extended.json").read_text())["metrics"]
chosen=max(variants,key=lambda k:(d[k]["hit"],d[k]["mrr"],-int(k[-1])))
(out/"frozen_weighted.json").write_text(json.dumps(dict(chosen=chosen,**run("held_out",[chosen])),indent=2))
