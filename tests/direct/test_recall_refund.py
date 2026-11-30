"""
Direct-mode tests for contracts/recall_refund.py.

Direct mode has no second contract runtime, so RecallRefund's cross-contract
reads are answered by a gl_call hook: CallContract returns a canned
RecallWatch get_entry result, PostMessage (withdraw transfers) is recorded.
"""

import types
from pathlib import Path

import pytest

from conftest import set_tx_time

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = str(ROOT / "contracts" / "recall_refund.py")
RW = "0x" + "33" * 20
NOW = "2026-11-30T20:00:00Z"
URL = "https://www.cpsc.gov/Recalls/2027/YiHe-US-Recalls-Easymake-Bed-Rails"


def entry(verdict="RECALLED", remedy="REFUND", last="2026-11-30T19:50:00Z", url=URL, model="HC030-3"):
    return {"id": 1, "url": url, "model": model, "verdict": verdict, "remedy": remedy, "listed": verdict == "RECALLED",
            "last_check": last, "last_status": "RECALL", "checks": 1}


def hx(a) -> str:
    return a.as_hex if hasattr(a, "as_hex") else "0x" + bytes(a).hex()


@pytest.fixture
def rr(direct_vm, direct_deploy, direct_alice):
    direct_vm.sender = direct_alice
    c = direct_deploy(CONTRACT, RW, 72)
    set_tx_time(direct_vm, NOW)
    state = {"entry": entry(), "views": [], "sent": []}
    from genlayer.py import calldata

    def hook(vm, request):
        if "CallContract" in request:
            cd = request["CallContract"]["calldata"]
            state["views"].append(cd)
            return bytes([0]) + calldata.encode(state["entry"])
        if "PostMessage" in request:
            m = request["PostMessage"]
            state["sent"].append({"to": hx(m["address"]).lower(), "value": int(m["value"])})
            return None
        return None

    direct_vm._gl_call_hook = hook
    return c, state


@pytest.fixture
def pool(rr, direct_vm, direct_bob):
    c, _ = rr
    direct_vm.sender = direct_bob
    direct_vm.value = 1_000
    pid = c.create_pool("Bob's Bed Shop")
    direct_vm.value = 0
    return pid


@pytest.fixture
def sale(rr, pool, direct_vm, direct_bob, direct_charlie):
    c, _ = rr
    direct_vm.sender = direct_bob
    return c.cover(pool, hx(direct_charlie), 1, 300, 365)


class TestPoolAndCover:
    def test_cover_reserves_and_snapshots_the_entry(self, rr, pool, sale):
        c, state = rr
        p = c.get_pool(pool)
        assert p["balance"] == "1000" and p["reserved"] == "300" and p["free"] == "700"
        s = c.get_sale(sale)
        assert s["status"] == "COVERED" and s["model"] == "HC030-3" and s["url"] == URL
        assert s["expires_at"] == "2027-11-30T20:00:00Z"
        assert state["views"][-1]["method"] == "get_entry" and state["views"][-1]["args"] == [1]

    def test_coverage_must_be_fully_funded(self, rr, pool, direct_vm, direct_bob, direct_charlie):
        c, _ = rr
        direct_vm.sender = direct_bob
        c.cover(pool, hx(direct_charlie), 1, 800)
        with direct_vm.expect_revert("cannot fully fund"):
            c.cover(pool, hx(direct_charlie), 1, 201)

    def test_only_seller_covers_and_not_itself(self, rr, pool, direct_vm, direct_bob, direct_charlie):
        c, _ = rr
        direct_vm.sender = direct_charlie
        with direct_vm.expect_revert("only the seller"):
            c.cover(pool, hx(direct_charlie), 1, 10)
        direct_vm.sender = direct_bob
        with direct_vm.expect_revert("cannot cover itself"):
            c.cover(pool, hx(direct_bob), 1, 10)

    def test_unknown_entry(self, rr, pool, direct_vm, direct_bob, direct_charlie):
        c, state = rr
        state["entry"] = {}
        direct_vm.sender = direct_bob
        with direct_vm.expect_revert("entry not found"):
            c.cover(pool, hx(direct_charlie), 9, 10)

    def test_seller_withdraws_only_unreserved(self, rr, pool, sale, direct_vm, direct_bob):
        c, state = rr
        direct_vm.sender = direct_bob
        with direct_vm.expect_revert("exceeds unreserved"):
            c.withdraw_free(pool, 701)
        c.withdraw_free(pool, 700)
        assert c.get_pool(pool)["free"] == "0"
        assert c.withdraw() == 700
        assert state["sent"][-1] == {"to": hx(direct_bob).lower(), "value": 700}

    def test_top_up(self, rr, pool, direct_vm):
        c, _ = rr
        direct_vm.value = 50
        assert c.top_up(pool) == "1050"
        direct_vm.value = 0
        with direct_vm.expect_revert("attach a value"):
            c.top_up(pool)

    def test_deploy_bounds(self, direct_vm, direct_deploy, direct_alice):
        direct_vm.sender = direct_alice
        with direct_vm.expect_revert("max_age_h"):
            direct_deploy(CONTRACT, RW, 0)


class TestClaim:
    def test_recalled_with_refund_pays_the_buyer(self, rr, pool, sale, direct_vm, direct_charlie):
        c, state = rr
        s = c.claim(sale)
        assert s["status"] == "REFUNDED" and s["paid_on"]["remedy"] == "REFUND"
        p = c.get_pool(pool)
        assert p["balance"] == "700" and p["reserved"] == "0" and p["paid"] == "300"
        assert c.balance_of(hx(direct_charlie)) == "300"
        direct_vm.sender = direct_charlie
        assert c.withdraw() == 300
        assert state["sent"][-1] == {"to": hx(direct_charlie).lower(), "value": 300}
        with direct_vm.expect_revert("sale is REFUNDED"):
            c.claim(sale)

    @pytest.mark.parametrize("e,msg", [
        (entry(remedy="REPLACE"), "official remedy is REPLACE"),
        (entry(verdict="NOT_LISTED", remedy="REFUND"), "not listed"),
        (entry(verdict="NOT_A_RECALL", remedy=""), "not a recall notice"),
        (entry(verdict="UNKNOWN", remedy="", last=""), "no good reading"),
        (entry(verdict="UNREADABLE", remedy=""), "no good reading"),
        (entry(last="2026-11-26T19:00:00Z"), "older than 72 h"),
        (entry(model="XT016"), "does not match"),
    ])
    def test_no_payout(self, rr, pool, sale, direct_vm, e, msg):
        c, state = rr
        state["entry"] = e
        with direct_vm.expect_revert(msg):
            c.claim(sale)
        assert c.get_sale(sale)["status"] == "COVERED" and c.get_pool(pool)["reserved"] == "300"

    def test_expired_coverage_cannot_claim_and_is_released(self, rr, pool, sale, direct_vm):
        c, _ = rr
        set_tx_time(direct_vm, "2027-06-01T00:00:00Z")
        with direct_vm.expect_revert("runs until"):
            c.release(sale)
        set_tx_time(direct_vm, "2027-12-01T00:00:00Z")
        with direct_vm.expect_revert("coverage expired"):
            c.claim(sale)
        assert c.release(sale)["status"] == "RELEASED"
        assert c.get_pool(pool)["reserved"] == "0" and c.get_pool(pool)["free"] == "1000"

    def test_views(self, rr, pool, sale):
        c, _ = rr
        assert c.list_pools()[0]["id"] == pool and c.list_sales()[0]["id"] == sale
        assert c.stats()["recall_watch"].lower() == RW and c.stats()["sales"] == 1


def _module():
    src = Path(CONTRACT).read_text()
    head = src.split("class RecallRefund(gl.Contract):")[0].replace("from genlayer import *", "")
    mod = types.ModuleType("rr_helpers")
    fake = types.SimpleNamespace(vm=types.SimpleNamespace(UserError=ValueError), message_raw={"datetime": NOW})
    mod.__dict__.update({"gl": fake, "allow_storage": lambda c: c, "u256": int, "u32": int, "Address": str})
    exec(compile(head, "recall_refund_helpers", "exec"), mod.__dict__)
    return mod


def test_decide_table():
    m = _module()
    now = m._parse(NOW)
    assert m.decide(entry(), now, 72) == (True, "recalled with a refund remedy")
    assert m.decide(entry(remedy="REPAIR"), now, 72)[0] is False
    assert m.decide(None, now, 72)[0] is False
    assert m.decide(entry(last="bad"), now, 72)[0] is False
