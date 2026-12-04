"""Pin for the Part 2 freeze (D-019).

This file is deliberately outside the set of hash-frozen release scripts: it is the one
place that says WHICH freeze file opens Test-B. `scripts/heldout.py` refuses any freeze
whose SHA-256 differs from FREEZE_SHA256, so a freeze minted from an edited tree cannot be
used without a visible change here, and it refuses a reviewer who is not listed.
"""
# SHA-256 of docs/evidence/part2-freeze-20261204/freeze.json. None means no freeze is in force.
FREEZE_SHA256 = None
# Human reviewers of D-019 named in docs/DECISIONS.md.
REVIEWERS = ("Shreyas Shukla",)
