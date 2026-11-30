#!/usr/bin/env python3
"""
Live run of RecallRefund on GenLayer studionet, driven by glkit.LiveRun
(https://github.com/yoyoblair333-wq/glkit). Resumable; every transaction is
recorded in live/run.json and rendered to docs/LIVE_EVIDENCE.md with
`python -m glkit evidence live/run.json docs/LIVE_EVIDENCE.md --refresh`.

RecallRefund reads the LIVE RecallWatch deployment (github.com/yoyoblair333-wq/recallwatch),
whose validators read real CPSC notices on 2026-11-30:
  entry 1  bed rails HC030-3            RECALLED, remedy REFUND  -> claim pays
  entry 2  XT016 (only in Related Recalls) NOT_LISTED            -> claim reverts
  entry 3  CO detectors KH158           RECALLED, remedy REPLACE -> claim reverts (refunds only)
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.environ.get("GLKIT_PATH", os.path.join(os.path.dirname(ROOT), "glkit")))

from glkit import LiveRun  # noqa: E402

GEN = 10 ** 18
RECALL_WATCH = "0xC651Fd87A826f64BCc2aa55c451D479E228709F3"


def main():
    run = LiveRun(os.path.join(ROOT, "live", "run.json"), roles=["owner", "seller", "buyer"],
                  keys_path=os.path.join(ROOT, "live", ".keys.json")).connect()
    rr = run.deploy("deploy_recall_refund", "owner", os.path.join(ROOT, "contracts", "recall_refund.py"),
                    [RECALL_WATCH, 72])
    buyer = run.s["roles"]["buyer"]
    run.write("create_pool", "seller", rr, "create_pool", ["Elm Street Home Goods (demo)"], value=3 * GEN)
    run.write("cover_bed_rails_HC030-3", "seller", rr, "cover", [1, buyer, 1, GEN, 365])
    run.write("cover_detector_KH158", "seller", rr, "cover", [1, buyer, 3, GEN, 365])
    run.write("cover_bed_rails_XT016", "seller", rr, "cover", [1, buyer, 2, GEN // 2, 365])
    run.write("cover_over_funds_must_revert", "seller", rr, "cover", [1, buyer, 1, GEN, 365])
    run.note("pool_after_cover", run.read(rr, "get_pool", [1]))
    run.write("claim_HC030-3_refund", "buyer", rr, "claim", [1])
    run.write("claim_KH158_replace_must_revert", "buyer", rr, "claim", [2])
    run.write("claim_XT016_not_listed_must_revert", "buyer", rr, "claim", [3])
    run.write("withdraw_reserved_must_revert", "seller", rr, "withdraw_free", [1, GEN])
    run.note("sale_1", run.read(rr, "get_sale", [1]))
    run.note("sale_2", run.read(rr, "get_sale", [2]))
    run.note("pool_after_claims", run.read(rr, "get_pool", [1]))
    run.note("buyer_balance", run.read(rr, "balance_of", [buyer]))
    run.write("buyer_withdraw", "buyer", rr, "withdraw", [])
    run.note("stats", run.read(rr, "stats", []))
    run.finish()


if __name__ == "__main__":
    main()
