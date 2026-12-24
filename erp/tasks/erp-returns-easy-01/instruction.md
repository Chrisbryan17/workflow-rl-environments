This is a fictional ERP ledger for a single simulated company. All records are synthetic, monetary amounts are integer minor currency units (cents), and all quantities are integers. You have only a read-only-analysis role. Use the records in /app/world.json; do not modify that file. Do not network, create real payment instructions, or write to a production system. Derive the requested output and write exactly one UTF-8 JSON object to /app/result.json. Extra/missing keys, duplicate JSON keys, type coercions (including floats for integers), or wrong rows fail. Array orders are specified below. The input rows may be shuffled; sequence determines chronological order. All IDs are case-sensitive.

# Returns authorization, credit memo exposure and duplicate-credit control

Determine how much new credit, if any, is due against recorded return receipts. Link return_receipts.rma_id to authorizations, then invoice_id to invoices. Each authorization references a distinct invoice in this scenario. An RMA has an initial remaining quantity min(authorized_qty, sold_qty), regardless of status. Process receipts ascending sequence. Sum only POSTED credit_history amount_cents linked to each return receipt; ignore VOID credits.

Check each receipt using this precedence:
1. VOID status → VOID.
2. RMA or linked invoice not found → UNKNOWN_AUTH.
3. Authorization not APPROVED → AUTH_DENIED.
4. Receipt day is before ship_day or after ship_day + 30 (inclusive window) → OUTSIDE_WINDOW.
5. Supplier differs from invoice → SUPPLIER_MISMATCH.
6. Quantity exceeds RMA remaining → QUANTITY_EXCEEDS_AUTH.
For all above, eligible and new credit = 0; do not consume authorization quantity.
7. Otherwise consume the whole receipt quantity from the RMA, regardless of credit history or condition. Compute eligible_cents from quantity × invoice unit_cents: GOOD = floor(90% of product), DAMAGED = floor(50%), NONRETURNABLE = 0. Use integer division after multiplication, not rounded per-unit prices.
Compare the sum of POSTED credits to eligible_cents, in order:
- prior credits greater than eligible → OVER_CREDITED; new credit = 0.
- eligible is zero → NO_CREDIT; new credit = 0.
- prior credits equal eligible → ALREADY_CREDITED; new credit = 0.
- otherwise CREDIT_DUE; new credit = eligible minus prior credit.

Output only:
- receipts: [{"id":receipt ID,"reason":one reason above,"eligible_cents":integer,"new_credit_cents":integer}], sorted by receipt ID.
- total_new_credit_cents: sum of new_credit_cents.
- remaining_rma_qty: [{"id":RMA ID,"quantity":remaining integer}], all RMAs including denied, sorted by ID.

This is a fictional credit recommendation only.

