// RecallRefund web app: reads the live RecallRefund + RecallWatch contracts on studionet and runs the
// refund flow with two per-browser burner keys (seller + buyer; testnet only, no real money).
import { createClient, createAccount, generatePrivateKey } from "genlayer-js";
import { studionet } from "genlayer-js/chains";

export const CONTRACT = "0x2144605B068Fc56D71A0b07811D7034EA9B0c3C5";
export const RECALL_WATCH = "0xC651Fd87A826f64BCc2aa55c451D479E228709F3";
const RPC = "https://studio.genlayer.com/api";
const EXPLORER = "https://explorer-studio.genlayer.com";
const KEYS = { seller: "recallrefund.seller.v1", buyer: "recallrefund.buyer.v1" };
const WEI = 10n ** 18n;

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const plain = (v) => {
  if (v instanceof Map) return Object.fromEntries([...v].map(([k, x]) => [k, plain(x)]));
  if (Array.isArray(v)) return v.map(plain);
  if (typeof v === "bigint") return Number(v) <= Number.MAX_SAFE_INTEGER ? Number(v) : v.toString();
  return v;
};
const gen = (wei) => {
  const w = BigInt(wei || 0);
  const whole = w / WEI, frac = (w % WEI).toString().padStart(18, "0").replace(/0+$/, "").slice(0, 4);
  return frac ? `${whole}.${frac} GEN` : `${whole} GEN`;
};
const toWei = (g) => { const [a, b = ""] = String(g).split("."); return BigInt(a || 0) * WEI + BigInt((b + "0".repeat(18)).slice(0, 18)); };
const link = (a) => `<a href="${EXPLORER}/address/${a}" target="_blank" rel="noopener"><code>${a.slice(0, 8)}…${a.slice(-4)}</code></a>`;

const reader = createClient({ chain: studionet });
const who = {};

function keys() {
  for (const role of ["seller", "buyer"]) {
    let k = localStorage.getItem(KEYS[role]);
    if (!k) { k = generatePrivateKey(); localStorage.setItem(KEYS[role], k); }
    const account = createAccount(k);
    who[role] = { account, client: createClient({ chain: studionet, account }) };
    $("me_" + role).textContent = account.address;
  }
}

const read = async (address, fn, args = []) => plain(await reader.readContract({ address, functionName: fn, args }));

async function fund(addr) {
  await fetch(RPC, { method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "sim_fundAccount", params: [addr, 10 * 1e18] }) }).catch(() => {});
}

async function send(role, fn, args, label, value = 0n, address = CONTRACT) {
  if (!who.seller) keys();
  const { account, client } = who[role];
  const log = $("log");
  log.textContent = `${label}: funding the ${role} test key…`;
  await fund(account.address);
  log.textContent = `${label}: sending…`;
  try {
    const hash = await client.writeContract({ address, functionName: fn, args, value });
    log.innerHTML = `${esc(label)}: tx sent, waiting for validators…`;
    const r = await client.waitForTransactionReceipt({ hash, status: "ACCEPTED", interval: 4000, retries: 200 });
    const lr = r?.consensus_data?.leader_receipt?.[0] || {};
    const err = lr?.result?.payload?.readable ?? "";
    log.innerHTML = `${esc(label)}: <a href="${EXPLORER}/tx/${esc(hash)}" target="_blank" rel="noopener">tx</a> ${esc(lr.execution_result || "")} ${esc(String(err).slice(0, 200))}`;
  } catch (e) {
    log.textContent = `${label} failed: ${String(e?.message || e).slice(0, 300)}`;
  }
  await refresh();
}

async function refresh() {
  try {
    const [stats, pools, sales] = await Promise.all([read(CONTRACT, "stats"), read(CONTRACT, "list_pools"), read(CONTRACT, "list_sales")]);
    $("stats").textContent = `${stats.pools} pool(s) · ${stats.sales} covered sale(s) · readings older than ${stats.max_age_h} h are refused`;
    $("pools").innerHTML = pools.map((p) => `<article class="card"><h3>#${p.id} · ${esc(p.name)}</h3><dl>
      <dt>Pool</dt><dd><b class="gold">${gen(p.balance)}</b> · reserved ${gen(p.reserved)} · free ${gen(p.free)}</dd>
      <dt>Refunded</dt><dd class="ok">${gen(p.paid)}</dd><dt>Seller</dt><dd>${link(p.seller)}</dd></dl></article>`).join("") || "<p class='muted'>No pools yet.</p>";
    $("sales").innerHTML = sales.map((s) => `<tr><td>#${s.id} (pool ${s.pool_id})</td><td>${esc(s.model)}<br><a href="${esc(s.url)}" target="_blank" rel="noopener" class="muted">notice</a></td>
      <td>${gen(s.amount)}</td><td>${esc(s.status)}</td>
      <td>${s.paid_on ? `${esc(s.paid_on.verdict)} · ${esc(s.paid_on.remedy)}<br><span class="muted">${esc(s.paid_on.last_check)}</span>` : "-"}</td>
      <td>${s.status === "COVERED" ? `<button data-claim="${s.id}">Claim</button>` : ""}</td></tr>`).join("") || "<tr><td colspan=6 class='muted'>No sales yet.</td></tr>";
    const list = await read(RECALL_WATCH, "list_entries", [1, 20]);
    const entries = await Promise.all(list.map((e) => read(RECALL_WATCH, "get_entry", [e.id])));
    $("entries").innerHTML = entries.map((e) => `<tr><td>${e.id}</td><td><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.url.replace("https://", "").slice(0, 60))}…</a></td>
      <td>${esc(e.model)}</td><td><b class="${e.verdict === "RECALLED" ? "ok" : "no"}">${esc(e.verdict)}</b></td><td>${esc(e.remedy || "-")}</td><td class="muted">${esc(e.last_check)}</td></tr>`).join("");
  } catch (e) {
    $("stats").textContent = "Could not read the contracts: " + String(e?.message || e).slice(0, 200);
  }
}

$("keys").addEventListener("click", () => { keys(); refresh(); });
$("mkpool").addEventListener("click", () => send("seller", "create_pool", ["Demo shop"], "create pool", 2n * WEI));
$("cover").addEventListener("click", () => {
  if (!who.seller) keys();
  send("seller", "cover", [Number($("pool").value), who.buyer.account.address, Number($("entry").value), toWei($("amt").value), 365], "cover sale");
});
$("recheck").addEventListener("click", () => send("buyer", "check", [Number($("entry").value)], `RecallWatch check of entry ${$("entry").value}`, 0n, RECALL_WATCH));
$("claim").addEventListener("click", () => send("buyer", "claim", [Number($("sale").value)], "claim"));
$("withdraw").addEventListener("click", () => send("buyer", "withdraw", [], "withdraw"));
document.addEventListener("click", (ev) => {
  const b = ev.target.closest("button[data-claim]");
  if (b) send("buyer", "claim", [Number(b.dataset.claim)], `claim sale #${b.dataset.claim}`);
});
$("addr").innerHTML = link(CONTRACT);
$("rwaddr").innerHTML = link(RECALL_WATCH);
if (localStorage.getItem(KEYS.seller)) keys();
refresh();
setInterval(refresh, 30000);
