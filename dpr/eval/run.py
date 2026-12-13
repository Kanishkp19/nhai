"""End-to-end seeded evaluation: python -m dpr.eval.run"""
from __future__ import annotations

import argparse
from pathlib import Path

from config.settings import DEFAULT_DB, OUT_DIR
from dpr.db.store import Store
from dpr.eval.inject import inject_all
from dpr.eval.score import match, precision_recall, write_accuracy_md
from dpr.pipeline import run

SEED = 7


def main() -> None:
    """Inject, rerun the no-LLM pipeline on the copy, score, write docs/accuracy.md."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--llm", action="store_true", help="run the LLM stages too; writes docs/accuracy_llm.md")
    a = ap.parse_args()
    base = Store(DEFAULT_DB)
    dst = OUT_DIR / "eval_data"
    seeded = inject_all(Path(a.data), dst, SEED, base)
    db = OUT_DIR / "eval.sqlite"
    for suffix in ("", "-wal", "-shm"):
        Path(str(db) + suffix).unlink(missing_ok=True)
    s = run(dst, db, use_llm=a.llm)
    res = match(Store(db).findings(s.run_id), seeded, baseline=base.findings())
    write_accuracy_md(res, Path("docs/accuracy_llm.md" if a.llm else "docs/accuracy.md"), {"seeded": len(seeded), "runtime_s": s.seconds,
                                                      "ungrounded_dropped": s.dropped_ungrounded})
    print(precision_recall(res))


if __name__ == "__main__":
    main()
