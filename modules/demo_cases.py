import csv
from functools import lru_cache
from pathlib import Path

@lru_cache(maxsize=1)
def scenarios():
    with (Path(__file__).resolve().parents[1] / "data" / "scenarios.csv").open(encoding="utf8") as f:
        return tuple(csv.DictReader(f))


def expanded_cases():
    outcomes = [
        ("Stopped", "The recipient paused before taking further action.", None),
        ("Checking", "The recipient is checking whether a debit occurred.", None),
        ("Disputed", "The recipient reported a disputed debit to the provider.", 1),
        ("Follow-up", "The recipient recorded a debit and requested a follow-up.", 2),
    ]
    for i, row in enumerate(scenarios()):
        for j, (label, outcome, scale) in enumerate(outcomes):
            number = i * 4 + j + 1
            reference = f"DEMO{number:08d}"
            yield dict(title=f"Synthetic {number:03d} · {row['title']} · {label}",
                       category=row["category"], description=f"Synthetic exercise. {row['scenario']} {outcome}",
                       days_ago=(number * 37) % 180, amount=(450 + 315*i)*scale if scale else None,
                       payment_method=("UPI", "Unspecified", "Unspecified", "Card / Banking",
                                       "Bank transfer", "Bank transfer")[i//4],
                       transaction_reference=reference if scale else None,
                       upi=f"demo.group{i+1:02d}@fictional" if j < 3 else f"demo.single{number:03d}@fictional",
                       url=f"https://case{i+1:02d}.example.org/review/{j//2}",
                       status="Unverified")
