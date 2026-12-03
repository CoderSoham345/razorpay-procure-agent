<div align="center">

# 🛡️ ProcureGuard AI — Agentic B2B Procurement Concierge

**Structured quote & invoice extraction, deterministic policy guardrails, human-in-the-loop (HITL) approval, and Razorpay settlement with SQLite audit logging.**

<p>
  <img alt="FastAPI" src="https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img alt="React + Vite" src="https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black" />
  <img alt="Gemini API" src="https://img.shields.io/badge/LLM-Gemini%202.5%20Flash-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" />
  <img alt="Razorpay" src="https://img.shields.io/badge/Payments-Razorpay%20Test-02042B?style=for-the-badge" />
  <img alt="SQLite" src="https://img.shields.io/badge/Audit%20Log-SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" />
</p>

</div>

---

## 📌 Overview & Problem Solved

B2B procurement teams frequently face **unverified price hikes**, **quantity mismatches against purchase orders**, and **departmental budget overruns** when processing quotes and invoices. Letting an LLM directly trigger payments creates financial risk.

**ProcureGuard AI** separates **extraction** from **execution**:
1. **Structured Extraction:** Uses Gemini (`gemini-2.5-flash`, with retry and `gemini-2.5-flash-lite` fallback) to parse vendor details, line items, unit prices, benchmark prices, PO quantities, and totals into strict schemas (`schemas.py`).
2. **Deterministic Policy Guardrails:** Evaluates extracted data in `rules.py` against budget caps, benchmark price tolerances, and PO quantity checks.
3. **Controlled Settlement & Auditability:** Auto-approves low-risk compliant quotes, drafts counter-offers for price variances, escalates high-risk/over-budget items for human approval, generates Razorpay payment links (with safe mock fallback when test keys are absent), and records every action in SQLite (`procurement.db`).

---

## 🔄 Workflow & Decision Routing

<table>
  <thead>
    <tr>
      <th>Stage</th>
      <th>Component</th>
      <th>Responsibility</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>1. Intake &amp; Extraction</strong></td>
      <td><code>POST /analyze-document</code></td>
      <td>Extracts structured quote/invoice fields via Gemini structured output with retry + model fallback.</td>
    </tr>
    <tr>
      <td><strong>2. Policy Guardrails</strong></td>
      <td><code>rules.py</code></td>
      <td>Checks department budget caps, unit-price variance vs. benchmark, and PO quantity mismatches.</td>
    </tr>
    <tr>
      <td><strong>3. Decision Routing</strong></td>
      <td><code>AUTO_APPROVE</code> / <code>NEGOTIATE</code> / <code>ESCALATE_HITL</code></td>
      <td>Generates payment link immediately, drafts a counter-offer, or holds payout pending human sign-off.</td>
    </tr>
    <tr>
      <td><strong>4. HITL Settlement</strong></td>
      <td><code>POST /approve-and-pay/{id}</code></td>
      <td>Records approver sign-off, generates the payment link, and updates the request status.</td>
    </tr>
    <tr>
      <td><strong>5. Audit Trail</strong></td>
      <td><code>SQLite</code> + <code>GET /requests</code></td>
      <td>Persists vendor, department, amount, decision, status, payment link URL, and UTC timestamp.</td>
    </tr>
  </tbody>
</table>

---

## 🧪 Demo Scenarios

<details open>
<summary><strong>1. Auto-Approve Flow</strong> — Within budget, benchmark tolerance, and PO quantity</summary>
<br />

* **Sample Input:** Quote from *TechNova Solutions* for IT Department (`PO Quantity: 5`, `5x USB-C Docking Stations`, within benchmark and budget).
* **Outcome:** Decision `AUTO_APPROVE` &rarr; generates payment link &rarr; logs `AUTO_LINK_READY` in SQLite.

</details>

<details>
<summary><strong>2. Negotiate Flow</strong> — Unit price above benchmark tolerance</summary>
<br />

* **Sample Input:** Quote from *CloudScale India* for IT Department (`3x Enterprise NVMe SSD Kits` quoted above benchmark price).
* **Outcome:** Decision `NEGOTIATE` &rarr; generates a drafted counter-offer message &rarr; logs `PENDING_ACTION` in SQLite.

</details>

<details>
<summary><strong>3. HITL Escalation Flow</strong> — Quantity mismatch + high spend / budget overrun</summary>
<br />

* **Sample Input:** Invoice from *Apex Office Systems* for Ops Department (`PO Quantity: 10` vs. `11x Ergonomic Chairs`, `INR 82,000`).
* **Outcome:** Decision `ESCALATE_HITL` &rarr; holds payout until **Approve &amp; Generate Payment Link** is clicked &rarr; updates status to `APPROVED_BY_Finance_Lead` with payment link.

</details>

---

## 🚀 Quick Start (Local Development)

### 1. Backend Setup (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
