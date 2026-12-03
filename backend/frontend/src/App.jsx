import { useEffect, useState } from "react";
import { CheckCircle2, ShieldAlert, MessageSquareWarning, Send, RefreshCw, CreditCard } from "lucide-react";

const API_BASE = "http://127.0.0.1:8000";

const PRESETS = [
  {
    label: "1. Auto-Approve (INR 20,000)",
    text: "Quote from TechNova Solutions for IT Department. PO Quantity: 5. Item: 5x USB-C Docking Stations at INR 4000 each. Total Amount: INR 20000.",
  },
  {
    label: "2. Negotiate Price Hike (INR 34,200)",
    text: "Quote from CloudScale India for IT Department. PO Quantity: 3. Item: 3x Enterprise NVMe SSD Kits at INR 11400 each (benchmark INR 9500). Total Amount: INR 34200.",
  },
  {
    label: "3. HITL Escalation (INR 82,000 + Qty Mismatch)",
    text: "Invoice from Apex Office Systems for Ops Department. PO Quantity: 10. Item: 11x Ergonomic Chairs at INR 7454 each. Total Amount: INR 82000.",
  },
];

export default function App() {
  const [docText, setDocText] = useState(PRESETS[0].text);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState("");

  async function loadHistory() {
    try {
      const res = await fetch(`${API_BASE}/requests`);
      if (res.ok) setHistory(await res.json());
    } catch {
      // ignore initial fetch error
    }
  }

  useEffect(() => {
    loadHistory();
  }, []);

  async function handleAnalyze(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/analyze-document`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_text: docText }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Analysis failed");
      setResult(data);
      await loadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove(requestId) {
    setApproving(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE}/approve-and-pay/${requestId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ approved_by: "Finance Lead" }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Approval failed");
      setResult((prev) => ({
        ...prev,
        approvedPayment: data,
      }));
      await loadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setApproving(false);
    }
  }

  const decision = result?.policy?.decision;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6">
      <div className="max-w-6xl mx-auto space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Agentic B2B Procurement Concierge</h1>
            <p className="text-sm text-slate-400">Structured extraction, deterministic policy guardrails, HITL approval & Razorpay settlement</p>
          </div>
          <button
            onClick={loadHistory}
            className="inline-flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm"
          >
            <RefreshCw className="w-4 h-4" /> Refresh Log
          </button>
        </header>

        <div className="flex flex-wrap gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => setDocText(p.text)}
              className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 hover:border-indigo-400 text-xs font-medium"
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form onSubmit={handleAnalyze} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h2 className="font-semibold text-lg">1. Quote / Invoice Input</h2>
            <textarea
              rows={6}
              value={docText}
              onChange={(e) => setDocText(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 p-3 text-sm focus:outline-none focus:border-indigo-500"
            />
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 font-medium text-sm"
            >
              <Send className="w-4 h-4" /> {loading ? "Analyzing..." : "Run Agent & Policy Check"}
            </button>
            {error && <p className="text-sm text-rose-400">{error}</p>}
          </form>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h2 className="font-semibold text-lg">2. Guardrail & Settlement Decision</h2>
            {!result ? (
              <p className="text-sm text-slate-400">Run a preset or custom document to inspect extracted fields and policy routing.</p>
            ) : (
              <div className="space-y-4 text-sm">
                <div className="flex items-center justify-between bg-slate-950 p-3 rounded-lg border border-slate-800">
                  <div>
                    <div className="font-semibold">{result.extracted.vendor_name} ({result.extracted.department})</div>
                    <div className="text-slate-400">
                      Total: INR {result.extracted.total_amount.toLocaleString("en-IN")} | PO Qty: {result.extracted.po_quantity}
                    </div>
                  </div>
                  <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${
                    decision === "AUTO_APPROVE"
                      ? "bg-emerald-950 text-emerald-300 border border-emerald-700"
                      : decision === "NEGOTIATE"
                      ? "bg-amber-950 text-amber-300 border border-amber-700"
                      : "bg-rose-950 text-rose-300 border border-rose-700"
                  }`}>
                    {decision}
                  </span>
                </div>

                <ul className="space-y-1.5 text-slate-300">
                  {result.policy.reasons.map((r, i) => (
                    <li key={i} className="flex items-start gap-2">
                      {decision === "AUTO_APPROVE" ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400 mt-0.5 shrink-0" />
                      ) : decision === "NEGOTIATE" ? (
                        <MessageSquareWarning className="w-4 h-4 text-amber-400 mt-0.5 shrink-0" />
                      ) : (
                        <ShieldAlert className="w-4 h-4 text-rose-400 mt-0.5 shrink-0" />
                      )}
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>

                {result.policy.counter_offer_message && (
                  <div className="bg-slate-950 border border-amber-800/60 rounded-lg p-3 space-y-1">
                    <div className="text-xs font-semibold text-amber-300">Drafted Counter-Offer</div>
                    <pre className="whitespace-pre-wrap text-xs text-slate-300 font-sans">{result.policy.counter_offer_message}</pre>
                  </div>
                )}

                {result.policy.requires_human_approval && !result.approvedPayment && (
                  <button
                    type="button"
                    onClick={() => handleApprove(result.request_id)}
                    disabled={approving}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 font-medium text-sm"
                  >
                    <CreditCard className="w-4 h-4" />
                    {approving ? "Approving..." : "Approve & Generate Payment Link"}
                  </button>
                )}

                {result.approvedPayment && (
                  <div className="bg-emerald-950/50 border border-emerald-700 rounded-lg p-3 text-emerald-200 text-xs">
                    Approved by {result.approvedPayment.approved_by} — Link: {result.approvedPayment.payment_link_url}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <h2 className="font-semibold text-lg">3. SQLite Audit & Request Log</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-4">Vendor</th>
                  <th className="py-2 pr-4">Dept</th>
                  <th className="py-2 pr-4">Amount (INR)</th>
                  <th className="py-2 pr-4">Decision</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2">Payment Link</th>
                </tr>
              </thead>
              <tbody>
                {history.map((row) => (
                  <tr key={row.id} className="border-b border-slate-900">
                    <td className="py-2 pr-4">{row.vendor_name}</td>
                    <td className="py-2 pr-4">{row.department}</td>
                    <td className="py-2 pr-4">{Number(row.total_amount).toLocaleString("en-IN")}</td>
                    <td className="py-2 pr-4">{row.decision}</td>
                    <td className="py-2 pr-4">{row.status}</td>
                    <td className="py-2 text-indigo-300 truncate max-w-xs">{row.payment_link_url || "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
