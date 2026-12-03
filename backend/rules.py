from schemas import ExtractedDocument, PolicyResult

DEPARTMENT_BUDGET_CAP: dict[str, float] = {
    "IT": 25000.0,
    "Ops": 25000.0,
    "Marketing": 30000.0,
    "General": 20000.0,
}

HITL_AMOUNT_THRESHOLD = 50000.0
MAX_UNIT_VARIANCE_RATIO = 1.08  # 8% above benchmark triggers negotiation


def evaluate_policy(doc: ExtractedDocument) -> PolicyResult:
    reasons: list[str] = []
    qty_mismatch = False
    price_hike_items: list[str] = []

    quoted_qty = sum(item.quantity for item in doc.line_items)
    if doc.po_quantity > 0 and quoted_qty != doc.po_quantity:
        qty_mismatch = True
        reasons.append(f"Quantity mismatch: document has {quoted_qty} units vs PO quantity {doc.po_quantity}.")

    for item in doc.line_items:
        if item.benchmark_price > 0 and item.unit_price > item.benchmark_price * MAX_UNIT_VARIANCE_RATIO:
            pct_over = ((item.unit_price - item.benchmark_price) / item.benchmark_price) * 100
            price_hike_items.append(
                f"{item.name}: quoted INR {item.unit_price:,.0f} vs benchmark INR {item.benchmark_price:,.0f} (+{pct_over:.1f}%)"
            )

    if price_hike_items:
        reasons.extend([f"Price variance on {entry}" for entry in price_hike_items])

    dept_cap = DEPARTMENT_BUDGET_CAP.get(doc.department, 20000.0)
    if doc.total_amount > dept_cap:
        reasons.append(f"Exceeds {doc.department} budget cap of INR {dept_cap:,.0f} (total: INR {doc.total_amount:,.0f}).")

    # 1. Hard Human-in-the-Loop escalation for high amounts or PO quantity mismatch
    if doc.total_amount > HITL_AMOUNT_THRESHOLD or qty_mismatch:
        if doc.total_amount > HITL_AMOUNT_THRESHOLD:
            reasons.append(f"Amount INR {doc.total_amount:,.0f} exceeds HITL threshold of INR {HITL_AMOUNT_THRESHOLD:,.0f}.")
        return PolicyResult(
            decision="ESCALATE_HITL",
            requires_human_approval=True,
            reasons=reasons,
            counter_offer_message=None,
            recommended_action="Hold payout and route to finance approver for manual verification.",
        )

    # 2. Negotiation flow when unit prices exceed benchmark tolerance
    if price_hike_items:
        counter_lines = "\n".join(f"- {entry}" for entry in price_hike_items)
        draft = (
            f"Hi {doc.vendor_name} team,\n\n"
            f"We reviewed your {doc.doc_type} for {doc.department}. Under our procurement policy, "
            f"unit rates must stay within 8% of benchmark pricing. Please review the variances below:\n"
            f"{counter_lines}\n\n"
            f"Kindly share a revised quote aligned with benchmark rates so we can proceed promptly.\n\n"
            f"Best,\nProcurement Desk"
        )
        return PolicyResult(
            decision="NEGOTIATE",
            requires_human_approval=True,
            reasons=reasons,
            counter_offer_message=draft,
            recommended_action="Send counter-offer to vendor before releasing funds.",
        )

    # 3. Clean auto-approval path
    if not reasons:
        reasons.append(f"Within {doc.department} budget cap (INR {dept_cap:,.0f}) and benchmark tolerances.")

    return PolicyResult(
        decision="AUTO_APPROVE",
        requires_human_approval=False,
        reasons=reasons,
        counter_offer_message=None,
        recommended_action="Eligible for automated settlement instruction.",
    )
