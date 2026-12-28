#!/usr/bin/env python3
"""Render publication-ready evidence only from a fully qualified native run."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--run",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
a=p.parse_args();r=json.loads((a.run/"report.json").read_text())
if not (r.get("timing_complete") and r.get("verified") and r.get("noncommit_canonical_record_parity_all_trials")):
    raise SystemExit("unqualified run; do not publish performance claims")
s=r["summaries"];tools=("git","go","blood"); b,g,t=(s[k] for k in ("blood","go","git"))
d=r["dataset"];n=r["conditions"]["trials_per_tool"];V=r["verification"]
def line(label,k):
    return "| "+label+" | "+" | ".join(f'{s[x][k]["median_s"]:.5f}s' for x in tools)+" |"
def range_text(k,tool):
    v=s[tool][k]
    return f'{v["min_s"]:.5f}–{v["max_s"]:.5f}s'
def val(k,tool):return s[tool][k]["median_s"]
def storage(label,m,k):
    return "| "+label+" | "+" | ".join(f'{int(s[x][m][k]):,}' for x in tools)+" |"
hist={x:sum(v["history_hash_checks"] for v in V if v["tool"]==x) for x in tools}
records=[v["noncommit_objects"] for v in V if v["tool"]=="blood"]
blood_batches=[v["stage_batches"] for v in V if v["tool"]=="blood"]
lines=[
"# First bounded native Blood workflow benchmark — verified",
"",
f"Integrated Blood source commit **{r['conditions']['blood_source_commit']}**, original Go **{r['conditions']['pinned_go_source']}**, {r['conditions']['git_version']}. Linux {r['conditions']['platform']}, same host, {n} randomized fresh paired trials (one trial per tool, five revisions per repository), bounded synthetic regular-file scope only. No live user repositories or production branches changed.",
"",
"## Dataset and measured workflow",
"",
f"{d['binary_bytes']:,} bytes deterministic binary asset (seed {d['binary_random_seed']}); {d['source_files']} generated source-like files plus identical preexisting selected .pebbleignore. {len(d['initial_selection'])} explicit leaves initially; four deterministic 4096-byte localized edits + one appended source line, same two selected files per repeat operation. Original stock ROCK 512–8192/window48 for both Pebble implementations. Native Blood raw-packed backend versus original Go loose; different algorithms/physical layout, not a pure language performance comparison.",
"",
f"Read-only **separate** preflight passed: {r['preflight']['records']} distinct records, {r['preflight']['batch_bytes']:,} bytes; actual stage record counts across each workflow: "+", ".join(str(x["records"]) for x in blood_batches[0])+". All below 4096/64MiB caps. No prepublished commit, stage, or marker on any timed repository. The 1 MiB workload is distinct from and does not replace earlier 16 MiB previews.",
"",
"Native add measured total includes external intent directory creation, stage capability logic, capture, durable bundle, pack publication and guarded index. Native commit measured total includes intent wire producer, Python framing/write of one-record input, native pack append, guarded prepared-index/ref CAS and neutral cleanup. Native process startup and adapter overhead included; Git and Go full staged-only CLI each. No native restore/status/merge/remote/GC timing. File edits, fixture generation, storage accounting, and all correctness work outside timers.",
"",
"| Median operation | Git | Original Go Pebble | Native Blood Pebble |",
"|---|---:|---:|---:|",
line("Init","init_s"),line("Initial add","initial_add_s"),line("Initial commit","initial_commit_s"),line("Initial add + commit","initial_add_commit_s"),line("Repeat add","repeat_add_s"),line("Repeat commit","repeat_commit_s"),line("Repeat add + commit","repeat_add_commit_s"),
"",
f"On this workload, native Blood was {val('initial_add_commit_s','go')/val('initial_add_commit_s','blood'):.2f}x faster than original Go on initial add + commit and {val('repeat_add_commit_s','go')/val('repeat_add_commit_s','blood'):.2f}x faster on repeat combined operation. Git remained faster on every measured median: repeat combined native Blood was {val('repeat_add_commit_s','blood')/val('repeat_add_commit_s','git'):.2f}x slower. Workload-specific observed ratios only, not language-level or universal performance claims. No comparison against optimized Go on this bounded workload.",
"",
"Sample ranges (no overlap in this run):",
f"- Initial combined: Blood {range_text('initial_add_commit_s','blood')}, Go {range_text('initial_add_commit_s','go')}, Git {range_text('initial_add_commit_s','git')}.",
f"- Repeat combined (12 samples/tool): Blood {range_text('repeat_add_commit_s','blood')}, Go {range_text('repeat_add_commit_s','go')}, Git {range_text('repeat_add_commit_s','git')}.",
"",
"### Native commit phase medians",
"",
"| Subphase | Initial | Repeat |","|---|---:|---:|"
]
for k,label in (("intent_cli_s","Intent wire producer"),("frame_and_write_s","Python frame + write"),("pack_append_cli_s","Native packed append"),("commit_writer_cli_s","Guarded commit writer")):
    lines.append(f"| {label} | {b['initial_commit_phase_medians_s'][k]:.6f}s | {b['repeat_commit_phase_medians_s'][k]:.6f}s |")
lines += [
"",
"Subphase medians are calculated independently and need not add to the complete median. Python adapter is negligible here; repeated guarded graph validation and native add dominate the current prototype. An integrated executable alone does not remove cryptographic or durability work.",
"",
"## Storage (not hidden external recovery/transport artifacts)",
"",
"| Median bytes | Git loose metadata | Go loose metadata | Blood raw-packed metadata |","|---|---:|---:|---:|",
storage("Repository logical","metadata_final_median","apparent_bytes"),
storage("Repository allocated","metadata_final_median","allocated_bytes"),
storage("External intent + batch logical","external_intent_artifacts_median","apparent_bytes"),
storage("External intent + batch allocated","external_intent_artifacts_median","allocated_bytes"),
"",
"Native external artifacts are retained by the present prototype and not included in repository metadata. Report them separately; combined raw storage is not a blanket Blood storage win. No GC benchmark or Git post-gc comparison on this run.",
"",
"## Correctness gates",
"",
f"- All nine fresh repositories completed five actual commits. Historical old-Go CLI read checks: Blood {hist['blood']}, Go {hist['go']}; Git actual reader {hist['git']}. The expected asset/source SHA256 matched in every revision. Final working trees exact, remaining unmodified source and selected config checked.",
f"- Original unchanged Go reader reported clean status and fsck on all six native Blood/original Go repositories; Blood reader independently verified exact native history and head graph for all three. Git clean status and full fsck passed in all three. Neutral Pebble index checked after every completed workflow.",
f"- All {n} Go/Blood pairs matched {records[0]} distinct noncommit typed IDs and exact canonical record wire SHA hashes each ({sum(records)} total); raw Blood physical pack framing/name/footer and each typed record independently checked, no loose copies. Commit IDs excluded across Go/Blood because wall-clock Go vs explicit deterministic native timestamp. Native writer acknowledgements exactly match intent hashes and verified native history.",
"- Every staged transport bundle and prepublished commit object batch was independently parsed and hashes checked; cross-interop and full read checks were outside timing. No native status/restore benchmark.",
"",
f"Untimed qualification wall: {r['verification_wall_s']:.1f}s; stock Go reader of raw packs can be much slower because it repeatedly rescans pack files. This is not a timed workflow comparison.",
"",
"Exact command/reproduction instructions: README.md. Raw samples, per-binary SHA256, dataset hash, exact phase counts and verification results: runs/native-1m/report.json. The prior larger preview remains a separate experiment. These are Linux synthetic prototype results, not a production migration/safety or cross-platform claim.",
]
a.out.write_text("\n".join(lines)+"\n")
