"""Build the real RH-011 index before/after table from archived measurements.

Reads docs/evidence/RH-011/observatory-summary.json (cloud phase=full run, 240 rows) and the
archived baseline plan gzip files. Nothing is estimated: speedups are the archived
baseline_median_ms / optimized_median_ms values. Neutral and negative results are preserved.
"""

import gzip
import json
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[2]
rh11 = root / "docs" / "evidence" / "RH-011"
summary = json.loads((rh11 / "observatory-summary.json").read_text(encoding="utf-8"))
rows = summary["rows"]
assert len(rows) == 240


def plan_nodes(plan: dict) -> list[str]:
    out = []

    def walk(node: dict) -> None:
        label = node.get("Node Type", "?")
        rel = node.get("Relation Name")
        out.append(f"{label}({rel})" if rel else label)
        for child in node.get("Plans", []) or node.get("children", []) or []:
            walk(child)

    walk(plan)
    return out


baseline_cache: dict[tuple[str, str], dict] = {}


def baseline_plan(scale: str, dist: str, workload: str) -> list[str]:
    key = (scale, dist)
    if key not in baseline_cache:
        with gzip.open(rh11 / f"plans-{scale}-{dist}-baseline.json.gz", "rt", encoding="utf-8") as f:
            baseline_cache[key] = json.load(f)
    entry = baseline_cache[key][workload][0][0]
    plan = entry.get("Plan", entry) if isinstance(entry, dict) else {}
    return plan_nodes(plan) if plan else ["NOT_PARSED"]


combined = [r for r in rows if r["configuration"] == "optimized"]
candidates = [r for r in rows if r["configuration"] not in ("baseline", "optimized")]
assert len(combined) == 84 and len(candidates) == 72, (len(combined), len(candidates))


def classify(r: dict) -> str:
    s = r["effect"]["speedup"]
    if s is None:
        return "NA"
    if s > 1.05:
        return "FASTER"
    if s < 0.95:
        return "SLOWER"
    return "NEUTRAL"


def fmt(v: float) -> str:
    return f"{v:.3f}".replace(".", ",") if isinstance(v, (int, float)) else str(v)


def line(r: dict, with_cfg: bool) -> str:
    bn = " → ".join(baseline_plan(r["scale"], r["distribution"], r["workload"])[:4])
    on = " → ".join(plan_nodes(r["plan"])[:4])
    idx = ", ".join(sorted(r.get("selected_indexes", {}).keys())) or "-"
    cfg = f"`{r['configuration']}` | " if with_cfg else ""
    return (
        f"| `{r['workload']}` | {r['scale']} / {r['distribution']} | {cfg}{fmt(r['baseline_median_ms'])} | "
        f"{fmt(r['optimized_median_ms'])} | {fmt(r['effect']['speedup'])}× | {classify(r)} | "
        f"{'Evet' if r['equivalent'] else 'HAYIR'} | {bn} | {on} | {idx} |"
    )


header_c = "| Sorgu | Ölçek / dağılım | Aday yapılandırma | Baseline medyan (ms) | İndeksli medyan (ms) | Hız oranı (baseline/indeksli) | Sonuç | Eşdeğer çıktı | Baseline plan (ilk 4 düğüm) | İndeksli plan (ilk 4 düğüm) | Seçilen indeks |"
header_o = header_c.replace("| Aday yapılandırma ", "")
sep_c = "|" + "---|" * 11
sep_o = "|" + "---|" * 10

cnt_c = Counter(classify(r) for r in candidates)
cnt_o = Counter(classify(r) for r in combined)
equiv_all = all(r["equivalent"] for r in rows)

md = [
    "# RH-011 Gerçek İndeks Öncesi / Sonrası Ölçüm Tablosu",
    "",
    "Bu dosya `docs/tools/build_rh011_table.py` ile `docs/evidence/RH-011/observatory-summary.json` (bulut `phase=full` koşusu, `240` satır) ve arşivlenmiş `plans-*-baseline.json.gz` planlarından deterministik üretilmiştir. Hız oranı = arşivlenmiş baseline medyanı / indeksli medyan; tahmini oran kullanılmamıştır. `240` toplam okuma senaryosu ve `273` Git blob sayısı yeniden çarpılmamıştır. Sıcak önbellek sentetik ölçümlerdir; üretim garantisi değildir.",
    "",
    f"- **Eşdeğer çıktı:** `{240}` kaydın tamamında `equivalent=true`" if equiv_all else "- **Eşdeğer çıktı:** BAZI KAYITLAR EŞDEĞER DEĞİL",
    f"- **Birleşik `optimized` yapılandırma (`84` satır = 14 iş yükü × 6 küme):** hızlanan `{cnt_o['FASTER']}`, nötr (`0,95–1,05×`) `{cnt_o['NEUTRAL']}`, yavaşlayan `{cnt_o['SLOWER']}`.",
    f"- **Tekil aday yapılandırmalar (`72` satır):** hızlanan `{cnt_c['FASTER']}`, nötr `{cnt_c['NEUTRAL']}`, yavaşlayan `{cnt_c['SLOWER']}`.",
    "- İndeksin her sorguyu hızlandırdığı iddia edilmez; nötr ve yavaşlayan sonuçlar aşağıda korunmuştur.",
    "",
    "## Birleşik `optimized` yapılandırma (84 satır)",
    "",
    header_o,
    sep_o,
]
for r in sorted(combined, key=lambda x: (x["scale"], x["distribution"], x["workload"])):
    md.append(line(r, False))
md += ["", "## Tekil aday yapılandırmalar (72 satır)", "", header_c, sep_c]
for r in sorted(candidates, key=lambda x: (x["scale"], x["distribution"], x["workload"], x["configuration"])):
    md.append(line(r, True))

(root / "docs" / "delivery" / "RH011_PERFORMANCE_TABLE.md").write_text("\n".join(md) + "\n", encoding="utf-8")
print("RH011_TABLE", "combined", dict(cnt_o), "candidates", dict(cnt_c), "equivalent_all", equiv_all)
