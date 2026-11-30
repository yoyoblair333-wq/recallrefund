# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""
RecallRefund - a seller-funded refund pool that pays buyers automatically when
a product they bought is officially recalled with a REFUND remedy
==========================================================================

The judgement lives in RecallWatch (a separate Intelligent Contract): its
validators read an official recall notice (CPSC, NHTSA, FDA ...) and agree on
{status, remedy, listed}. RecallRefund has no model and fetches nothing. It
reads that agreed record through cross-contract calls and applies a refund
policy in plain code:

    pay the covered amount  iff  RecallWatch verdict == RECALLED
                                 and remedy == REFUND
                                 and the reading is at most max_age_h old
                                 and the coverage has not expired

Money rules
- A seller funds a pool. `cover` registers one sale (buyer, RecallWatch entry,
  amount, coverage days) and RESERVES the amount: coverage is always fully
  funded, and the seller can only withdraw unreserved funds.
- `claim` moves the reserved amount to the buyer's withdrawable balance.
- After coverage expires without a refundable recall, anyone can `release`
  the reservation back to the pool.
- Other remedies (REPLACE, REPAIR ...) are not paid by this pool; the claim
  reverts with the remedy so the buyer knows to use the manufacturer's remedy.

Errors that are the caller's fault start with [EXPECTED].
"""

from genlayer import *

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


SCHEMA_ID = "recallrefund.v1"
MAX_NAME = 80
MAX_AGE_H = 24 * 30
MAX_COVER_DAYS = 730
MAX_LIST = 50
ERR = "[EXPECTED]"


@allow_storage
@dataclass
class Pool:
    id: u256
    seller: Address
    name: str
    balance: u256          # wei held for this pool
    reserved: u256         # part of balance reserved for open coverage
    paid: u256             # total refunded to buyers
    sales: u32
    created_at: str


@allow_storage
@dataclass
class Sale:
    id: u256
    pool_id: u256
    buyer: Address
    entry_id: u256         # RecallWatch entry (official notice URL + model)
    url: str               # snapshot from RecallWatch at cover time
    model: str
    amount: u256
    status: str            # COVERED | REFUNDED | RELEASED
    covered_at: str
    expires_at: str
    settled_at: str
    reading_json: str      # the RecallWatch record a claim was paid on


def _fail(msg: str):
    raise gl.vm.UserError(f"{ERR} {msg}")


def _parse(ts: str) -> datetime:
    dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _now() -> datetime:
    try:
        return _parse(gl.message_raw["datetime"])
    except Exception:
        _fail("unparseable transaction datetime")
        raise


def decide(entry: dict, now: datetime, max_age_h: int) -> tuple:
    """Pure policy over a RecallWatch entry: (pay: bool, reason: str)."""
    if not isinstance(entry, dict):
        return False, "RecallWatch returned no entry"
    verdict = str(entry.get("verdict", "UNKNOWN"))
    if verdict in ("UNKNOWN", "UNREADABLE") or not entry.get("last_check"):
        return False, f"RecallWatch has no good reading yet ({verdict}); call check on RecallWatch first"
    try:
        age = now - _parse(str(entry["last_check"]))
    except Exception:
        return False, "RecallWatch reading has no valid time"
    if age > timedelta(hours=max_age_h):
        return False, f"RecallWatch reading is older than {max_age_h} h; call check on RecallWatch first"
    if verdict == "NOT_LISTED":
        return False, "the notice is a recall, but this model is not listed on it"
    if verdict == "NOT_A_RECALL":
        return False, "the page is not a recall notice"
    if verdict != "RECALLED":
        return False, f"verdict {verdict}"
    remedy = str(entry.get("remedy", ""))
    if remedy != "REFUND":
        return False, f"recalled, but the official remedy is {remedy or 'unclear'}; this pool pays refunds only"
    return True, "recalled with a refund remedy"


class RecallRefund(gl.Contract):
    owner: Address
    recall_watch: Address
    max_age_h: u32
    next_pool: u256
    next_sale: u256
    pools: TreeMap[u256, Pool]
    sales: TreeMap[u256, Sale]
    balances: TreeMap[str, u256]

    def __init__(self, recall_watch: str, max_age_h: int = 72):
        if isinstance(max_age_h, bool) or not 1 <= int(max_age_h) <= MAX_AGE_H:
            _fail(f"max_age_h must be 1..{MAX_AGE_H}")
        self.owner = gl.message.sender_address
        self.recall_watch = Address(recall_watch)
        self.max_age_h = u32(int(max_age_h))
        self.next_pool = u256(1)
        self.next_sale = u256(1)

    # ------------------------------------------------------------- helpers

    def _rw(self):
        return gl.get_contract_at(self.recall_watch)

    def _pool(self, pool_id: int) -> Pool:
        if isinstance(pool_id, bool) or int(pool_id) < 1 or u256(int(pool_id)) not in self.pools:
            _fail("pool not found")
        return self.pools[u256(int(pool_id))]

    def _sale(self, sale_id: int) -> Sale:
        if isinstance(sale_id, bool) or int(sale_id) < 1 or u256(int(sale_id)) not in self.sales:
            _fail("sale not found")
        return self.sales[u256(int(sale_id))]

    def _free(self, p: Pool) -> int:
        return int(p.balance) - int(p.reserved)

    def _credit(self, who: Address, amount: int) -> None:
        k = who.as_hex.lower()
        self.balances[k] = u256(int(self.balances.get(k, u256(0))) + amount)

    # ------------------------------------------------------------- sellers

    @gl.public.write.payable
    def create_pool(self, name: str) -> int:
        n = str(name).strip()
        if not 2 <= len(n) <= MAX_NAME:
            _fail(f"name must be 2..{MAX_NAME} characters")
        pid = self.next_pool
        self.pools[pid] = Pool(id=pid, seller=gl.message.sender_address, name=n, balance=u256(int(gl.message.value)),
                               reserved=u256(0), paid=u256(0), sales=u32(0), created_at=_iso(_now()))
        self.next_pool = u256(int(pid) + 1)
        return int(pid)

    @gl.public.write.payable
    def top_up(self, pool_id: int) -> str:
        p = self._pool(pool_id)
        if int(gl.message.value) <= 0:
            _fail("attach a value to top up")
        p.balance = u256(int(p.balance) + int(gl.message.value))
        return str(int(p.balance))

    @gl.public.write
    def withdraw_free(self, pool_id: int, amount: int) -> str:
        """The seller takes back unreserved funds only."""
        p = self._pool(pool_id)
        if gl.message.sender_address != p.seller:
            _fail("only the seller can withdraw pool funds")
        if isinstance(amount, bool) or int(amount) <= 0:
            _fail("amount must be positive")
        if int(amount) > self._free(p):
            _fail(f"amount exceeds unreserved funds ({self._free(p)})")
        p.balance = u256(int(p.balance) - int(amount))
        self._credit(p.seller, int(amount))
        return str(int(p.balance))

    @gl.public.write
    def cover(self, pool_id: int, buyer: str, entry_id: int, amount: int, cover_days: int = 365) -> int:
        """Register a sale: if the RecallWatch entry turns RECALLED + REFUND, the buyer gets `amount`."""
        p = self._pool(pool_id)
        if gl.message.sender_address != p.seller:
            _fail("only the seller can cover a sale")
        b = Address(buyer)
        if b == p.seller:
            _fail("the seller cannot cover itself")
        if isinstance(amount, bool) or int(amount) <= 0:
            _fail("amount must be positive")
        if int(amount) > self._free(p):
            _fail(f"pool cannot fully fund this coverage (unreserved {self._free(p)})")
        if isinstance(cover_days, bool) or not 1 <= int(cover_days) <= MAX_COVER_DAYS:
            _fail(f"cover_days must be 1..{MAX_COVER_DAYS}")
        if isinstance(entry_id, bool) or int(entry_id) < 1:
            _fail("entry_id must be a RecallWatch entry id")
        e = self._rw().view().get_entry(int(entry_id))
        if not isinstance(e, dict) or not e.get("url"):
            _fail("RecallWatch entry not found")
        now = _now()
        sid = self.next_sale
        self.sales[sid] = Sale(id=sid, pool_id=p.id, buyer=b, entry_id=u256(int(entry_id)), url=str(e["url"]),
                               model=str(e.get("model", "")), amount=u256(int(amount)), status="COVERED",
                               covered_at=_iso(now), expires_at=_iso(now + timedelta(days=int(cover_days))),
                               settled_at="", reading_json="")
        p.reserved = u256(int(p.reserved) + int(amount))
        p.sales = u32(int(p.sales) + 1)
        self.next_sale = u256(int(sid) + 1)
        return int(sid)

    # ------------------------------------------------------------- buyers / anyone

    @gl.public.write
    def claim(self, sale_id: int) -> dict:
        """Pay the buyer if RecallWatch says RECALLED with a REFUND remedy. Anyone may call; the buyer is paid."""
        s = self._sale(sale_id)
        if s.status != "COVERED":
            _fail(f"sale is {s.status}")
        now = _now()
        if now > _parse(s.expires_at):
            _fail("coverage expired")
        e = self._rw().view().get_entry(int(s.entry_id))
        if isinstance(e, dict) and (str(e.get("url")) != s.url or str(e.get("model")) != s.model):
            _fail("RecallWatch entry does not match the covered sale")
        pay, reason = decide(e, now, int(self.max_age_h))
        if not pay:
            _fail(reason)
        p = self.pools[s.pool_id]
        amt = int(s.amount)
        p.reserved = u256(int(p.reserved) - amt)
        p.balance = u256(int(p.balance) - amt)
        p.paid = u256(int(p.paid) + amt)
        self._credit(s.buyer, amt)
        s.status = "REFUNDED"
        s.settled_at = _iso(now)
        s.reading_json = json.dumps({"verdict": e.get("verdict"), "remedy": e.get("remedy"),
                                     "last_check": e.get("last_check"), "listed": e.get("listed")}, sort_keys=True)
        return self.get_sale(sale_id)

    @gl.public.write
    def release(self, sale_id: int) -> dict:
        """After coverage expires unpaid, return the reservation to the pool. Anyone may call."""
        s = self._sale(sale_id)
        if s.status != "COVERED":
            _fail(f"sale is {s.status}")
        if _now() <= _parse(s.expires_at):
            _fail(f"coverage runs until {s.expires_at}")
        p = self.pools[s.pool_id]
        p.reserved = u256(int(p.reserved) - int(s.amount))
        s.status = "RELEASED"
        s.settled_at = _iso(_now())
        return self.get_sale(sale_id)

    @gl.public.write
    def withdraw(self) -> int:
        me = gl.message.sender_address
        k = me.as_hex.lower()
        amt = int(self.balances.get(k, u256(0)))
        if amt <= 0:
            _fail("nothing to withdraw")
        self.balances[k] = u256(0)
        gl.get_contract_at(me).emit_transfer(value=u256(amt))
        return amt

    # ------------------------------------------------------------- views

    @gl.public.view
    def get_pool(self, pool_id: int) -> dict:
        p = self._pool(pool_id)
        return {"id": int(p.id), "seller": p.seller.as_hex, "name": p.name, "balance": str(int(p.balance)),
                "reserved": str(int(p.reserved)), "free": str(self._free(p)), "paid": str(int(p.paid)),
                "sales": int(p.sales), "created_at": p.created_at}

    @gl.public.view
    def get_sale(self, sale_id: int) -> dict:
        s = self._sale(sale_id)
        return {"id": int(s.id), "pool_id": int(s.pool_id), "buyer": s.buyer.as_hex, "entry_id": int(s.entry_id),
                "url": s.url, "model": s.model, "amount": str(int(s.amount)), "status": s.status,
                "covered_at": s.covered_at, "expires_at": s.expires_at, "settled_at": s.settled_at,
                "paid_on": json.loads(s.reading_json) if s.reading_json else None}

    @gl.public.view
    def list_pools(self) -> list:
        out, i = [], int(self.next_pool) - 1
        while i >= 1 and len(out) < MAX_LIST:
            out.append(self.get_pool(i))
            i -= 1
        return out

    @gl.public.view
    def list_sales(self) -> list:
        out, i = [], int(self.next_sale) - 1
        while i >= 1 and len(out) < MAX_LIST:
            out.append(self.get_sale(i))
            i -= 1
        return out

    @gl.public.view
    def balance_of(self, who: str) -> str:
        return str(int(self.balances.get(Address(who).as_hex.lower(), u256(0))))

    @gl.public.view
    def stats(self) -> dict:
        return {"schema": SCHEMA_ID, "owner": self.owner.as_hex, "recall_watch": self.recall_watch.as_hex,
                "max_age_h": int(self.max_age_h), "pools": int(self.next_pool) - 1, "sales": int(self.next_sale) - 1}
