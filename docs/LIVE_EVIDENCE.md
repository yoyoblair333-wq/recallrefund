# Live evidence

Rendered by `glkit evidence` from the live-run JSON, which the run script wrote from chain data. Test-network GEN has no value; all keys are throwaway test keys.

Network: Genlayer Studio Network

## Contracts

| Deploy step | Address |
|---|---|
| deploy_recall_refund | [`0x2144605B068Fc56D71A0b07811D7034EA9B0c3C5`](https://explorer-studio.genlayer.com/address/0x2144605B068Fc56D71A0b07811D7034EA9B0c3C5) |

## Roles (throwaway keys)

| Role | Address |
|---|---|
| owner | `0x60d1b946fd8533e838257ed82B8042413Bd494eb` |
| seller | `0xff1fF1D4261E8FF2EBD0435D2A9273B58A7b7e25` |
| buyer | `0x4912f8AA907461970F157b2ac057Cda695060929` |

## Transactions

| # | Step | Tx | Status | Consensus | Leader execution | Votes | Contract error |
|---|---|---|---|---|---|---|---|
| 1 | deploy_recall_refund | [`0x33680f4c…47ed99`](https://explorer-studio.genlayer.com/tx/0x33680f4c356ced8667b90a829026ad4a3d99391a031de8a489a574c4ca47ed99) | finalized/accepted | MAJORITY_AGREE | SUCCESS | agree 4, idle 1 |  |
| 2 | create_pool | [`0x3d98d412…83bec0`](https://explorer-studio.genlayer.com/tx/0x3d98d412e711ddb78eda5de3a396ae787358cbf13ebf1f2cfcf522b8b983bec0) | finalized/accepted | MAJORITY_AGREE | SUCCESS | agree 3, idle 2 |  |
| 3 | cover_bed_rails_HC030-3 | [`0x8a50374f…87ff40`](https://explorer-studio.genlayer.com/tx/0x8a50374f5bc0bbd5afe2eaa1a6a1360bf460d3f508f3c65ec6c0b0447b87ff40) | finalized/accepted | MAJORITY_AGREE | SUCCESS | agree 3, idle 2 |  |
| 4 | cover_detector_KH158 | [`0xe87fe2f4…a3d096`](https://explorer-studio.genlayer.com/tx/0xe87fe2f410a17634f85fe13ad3f6f0628af3ca82ff3bd3b3c50379b1eda3d096) | finalized/accepted | MAJORITY_AGREE | SUCCESS | agree 4, idle 1 |  |
| 5 | cover_bed_rails_XT016 | [`0xd7c65c35…2370d0`](https://explorer-studio.genlayer.com/tx/0xd7c65c3525cf60439b3c8cbfe9c4e29a57566dc91a74deab5e4cd535522370d0) | finalized/accepted | MAJORITY_AGREE | SUCCESS | agree 3, idle 2 |  |
| 6 | cover_over_funds_must_revert | [`0x877fbfc7…4a1843`](https://explorer-studio.genlayer.com/tx/0x877fbfc7751da78804258c73d7b02e6494b5777a6e9c02c4ec842203bd4a1843) | finalized/accepted | MAJORITY_AGREE | ERROR | agree 3, idle 2 | [EXPECTED] pool cannot fully fund this coverage (unreserved 500000000000000000) |
| 7 | claim_HC030-3_refund | [`0x91329934…db6263`](https://explorer-studio.genlayer.com/tx/0x913299347b28459548927da49fee068b51753c26ca4e33d9b661f012cfdb6263) | finalized/accepted | MAJORITY_AGREE | SUCCESS | agree 3, idle 2 |  |
| 8 | claim_KH158_replace_must_revert | [`0xe48c56dd…cf1d77`](https://explorer-studio.genlayer.com/tx/0xe48c56dd5cab9bff219769ec2bc5ffd2b40d4e44d395748987cece15c3cf1d77) | finalized/accepted | MAJORITY_AGREE | ERROR | agree 3, idle 2 | [EXPECTED] recalled, but the official remedy is REPLACE; this pool pays refunds only |
| 9 | claim_XT016_not_listed_must_revert | [`0x1932c330…f6268c`](https://explorer-studio.genlayer.com/tx/0x1932c33096f64d7bd20b8ecffdf67feb4b2c16b2913c49c3f52a0c47aef6268c) | finalized/accepted | MAJORITY_AGREE | ERROR | agree 4, idle 1 | [EXPECTED] the notice is a recall, but this model is not listed on it |
| 10 | withdraw_reserved_must_revert | [`0x78b36c93…a010ed`](https://explorer-studio.genlayer.com/tx/0x78b36c933bc67c3c6a5841d03dd6e8845d987b9f1195aa3b104c69ae65a010ed) | finalized/accepted | MAJORITY_AGREE | ERROR | agree 3, idle 2 | [EXPECTED] amount exceeds unreserved funds (500000000000000000) |
| 11 | buyer_withdraw | [`0xe14d8bd6…ad6469`](https://explorer-studio.genlayer.com/tx/0xe14d8bd6083835e3444a68453d5ed496c0e2b2831d72c08f6dc6102180ad6469) | canceled/None | NO_MAJORITY | SUCCESS |  |  |

## State read back from the contracts

### pool_after_cover

```json
{
 "balance": "3000000000000000000",
 "created_at": "2026-11-30T21:33:40Z",
 "free": "500000000000000000",
 "id": 1,
 "name": "Elm Street Home Goods (demo)",
 "paid": "0",
 "reserved": "2500000000000000000",
 "sales": 3,
 "seller": "0xff1fF1D4261E8FF2EBD0435D2A9273B58A7b7e25"
}
```

### sale_1

```json
{
 "amount": "1000000000000000000",
 "buyer": "0x4912f8AA907461970F157b2ac057Cda695060929",
 "covered_at": "2026-11-30T21:33:51Z",
 "entry_id": 1,
 "expires_at": "2027-11-30T21:33:51Z",
 "id": 1,
 "model": "HC030-3",
 "paid_on": {
  "last_check": "2026-11-30T19:50:35Z",
  "listed": true,
  "remedy": "REFUND",
  "verdict": "RECALLED"
 },
 "pool_id": 1,
 "settled_at": "2026-11-30T21:34:35Z",
 "status": "REFUNDED",
 "url": "https://www.cpsc.gov/Recalls/2027/YiHe-US-Recalls-Easymake-Bed-Rails-Due-to-Risk-of-Serious-Injury-or-Death-from-Entrapment-and-Asphyxiation-Violate-Mandatory-Standard-for-Adult-Portable-Bed-Rails"
}
```

### sale_2

```json
{
 "amount": "1000000000000000000",
 "buyer": "0x4912f8AA907461970F157b2ac057Cda695060929",
 "covered_at": "2026-11-30T21:34:02Z",
 "entry_id": 3,
 "expires_at": "2027-11-30T21:34:02Z",
 "id": 2,
 "model": "KH158",
 "paid_on": null,
 "pool_id": 1,
 "settled_at": "",
 "status": "COVERED",
 "url": "https://www.cpsc.gov/Recalls/2027/Zenara-Recalls-4-in-1-Plug-in-Steadfast-Haven-Carbon-Monoxide-CO-and-Natural-Gas-Detectors-Due-to-Risk-of-Serious-Injury-or-Death-from-Failure-to-Alert-Consumers-to-Hazardous-Levels-of-Gas-and-CO"
}
```

### pool_after_claims

```json
{
 "balance": "2000000000000000000",
 "created_at": "2026-11-30T21:33:40Z",
 "free": "500000000000000000",
 "id": 1,
 "name": "Elm Street Home Goods (demo)",
 "paid": "1000000000000000000",
 "reserved": "1500000000000000000",
 "sales": 3,
 "seller": "0xff1fF1D4261E8FF2EBD0435D2A9273B58A7b7e25"
}
```

### buyer_balance

```json
"1000000000000000000"
```

### stats

```json
{
 "max_age_h": 72,
 "owner": "0x60d1b946fd8533e838257ed82B8042413Bd494eb",
 "pools": 1,
 "recall_watch": "0xC651Fd87A826f64BCc2aa55c451D479E228709F3",
 "sales": 3,
 "schema": "recallrefund.v1"
}
```

Run finished at 2026-11-30T21:41:55Z.
