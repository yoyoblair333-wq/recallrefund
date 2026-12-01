# RecallRefund

**A seller-funded refund pool that pays buyers automatically when GenLayer validators agree a product was officially recalled with a refund remedy.**

- Live app: https://yoyoblair333-wq.github.io/recallrefund/
- Live contract (studionet): [`0x2144605B068Fc56D71A0b07811D7034EA9B0c3C5`](https://explorer-studio.genlayer.com/address/0x2144605B068Fc56D71A0b07811D7034EA9B0c3C5)
- Reads the live **RecallWatch** contract: [`0xC651Fd87A826f64BCc2aa55c451D479E228709F3`](https://explorer-studio.genlayer.com/address/0xC651Fd87A826f64BCc2aa55c451D479E228709F3) ([source in this repo: `contracts/recall_watch.py`](contracts/recall_watch.py); also at [recallwatch](https://github.com/yoyoblair333-wq/recallwatch))
- Every transaction of the live run: [docs/LIVE_EVIDENCE.md](docs/LIVE_EVIDENCE.md)

## The problem

When a product is recalled with a refund, buyers have to find the notice, prove the purchase, contact the firm and wait. Many never claim. Marketplaces and retailers that want to stand behind what they sell have no neutral, automatic trigger: "was this exact model recalled, and is the remedy a refund?" is a reading of a government web page.

## How it works

1. **RecallWatch** (separate Intelligent Contract) tracks an official notice URL and model number on allow-listed government hosts (CPSC, NHTSA, FDA, FSIS, Health Canada …). Its validators read the notice and agree on `{status, remedy, listed}`. The model number match is pure code, and "Related Recalls" sections are cut off.
2. **A seller creates a pool** (`create_pool`, with value) and **covers each sale** with `cover(pool, buyer, recallwatch_entry, amount, cover_days)`. The amount is **reserved**, so every coverage is fully funded, and the seller can withdraw only unreserved funds. The RecallWatch URL and model are snapshotted at cover time.
3. **Claim.** `claim(sale)` (anyone may call; the buyer is paid) reads RecallWatch's agreed entry through a cross-contract view call and applies plain-code policy:

```
pay   iff  verdict == RECALLED  and  remedy == REFUND
           and the reading is at most max_age_h old
           and the coverage has not expired
           and the entry still matches the snapshotted URL + model
```

   Otherwise the claim reverts with the reason (remedy is REPLACE, model not listed, not a recall page, no fresh reading …), and the reservation stays in place.
4. **Expiry.** After `cover_days` without a refundable recall, anyone can `release` the reservation back to the pool.
5. **Withdraw.** Buyers and sellers pull credited funds with `withdraw`.

## Why GenLayer

RecallRefund itself has no model and fetches nothing. The judgement (is this page a recall notice, is this model on it, is the remedy a refund) is a validator-consensus fact from RecallWatch. RecallRefund turns that agreed fact into money movement with auditable code. It's the "Intelligent Contract as oracle, ordinary contract as escrow" pattern.

## Live run (studionet, real CPSC notices read by RecallWatch on 2026-11-30)

| Step | Result |
|---|---|
| Seller creates a 3 GEN pool and covers 3 sales for one buyer | 1 GEN on bed rails **HC030-3** (entry 1), 1 GEN on CO detectors **KH158** (entry 3), 0.5 GEN on **XT016** (entry 2) |
| Covering a 4th sale for 1 GEN | reverts: `[EXPECTED] pool cannot fully fund this coverage (unreserved 0.5 GEN)` |
| Claim HC030-3 | **REFUNDED** 1 GEN, paid on RecallWatch `RECALLED / REFUND` (reading 2026-11-30T19:50:35Z) |
| Claim KH158 | reverts: `[EXPECTED] recalled, but the official remedy is REPLACE; this pool pays refunds only` |
| Claim XT016 | reverts: `[EXPECTED] the notice is a recall, but this model is not listed on it` (XT016 appears only in another firm's "Related Recalls") |
| Seller withdraws 1 GEN | reverts: `[EXPECTED] amount exceeds unreserved funds (0.5 GEN)` |

Pool after the run: balance 2 GEN, reserved 1.5 GEN, refunded 1 GEN; buyer's withdrawable balance 1 GEN.

The buyer's `withdraw` transaction was canceled by studionet itself (`NO_MAJORITY`, no validator votes), the same network behaviour seen for every `withdraw` in our [Deposit Court](https://github.com/yoyoblair333-wq/depositcourt) run today. The refund remains credited in the contract ledger (`balance_of`), and the withdraw path is covered by direct-mode tests.

## Quickstart

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
genvm-lint check contracts/recall_refund.py
python -m pytest tests/direct -q          # 18 direct-mode tests (cross-contract reads answered by a gl_call hook)
python scripts/live_run.py                # studionet live run (needs genlayer-py >= 0.19 and glkit)
cd web && npm install && npm run build    # rebuilds docs/app.js
```

The tests cover:
- reservation and snapshotting at cover time;
- fully-funded coverage;
- seller-only cover, and no self-cover;
- unknown entries;
- unreserved-only seller withdrawals and top-ups;
- a refund paid and withdrawn, with no double claim;
- the seven no-payout cases (REPLACE remedy, NOT_LISTED, NOT_A_RECALL, UNKNOWN, UNREADABLE, a stale reading, a mismatched entry);
- expiry and release;
- the views and the pure decision table.

## Honest scope

- **The seller decides what to cover.** RecallRefund guarantees that covered sales are funded and paid by rule. It does not discover purchases by itself.
- **Refund remedies only.** Replacement and repair remedies are left to the manufacturer; a pool for those would need a price for "a replacement".
- **Freshness is enforced, not triggered.** If the RecallWatch reading is older than 72 h, the claimant (or anyone) calls `check` on RecallWatch first, then `claim`. The web app has a **Refresh RecallWatch reading** button for this.

## License

MIT. Built by 3books (`@ElectronNRG`) · GenLayer referral `JTR01FHP`.
