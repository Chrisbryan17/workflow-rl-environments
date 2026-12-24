This is a fictional ERP ledger for a single simulated company. All records are synthetic, monetary amounts are integer minor currency units (cents), and all quantities are integers. You have only a read-only-analysis role. Use the records in /app/world.json; do not modify that file. Do not network, create real payment instructions, or write to a production system. Derive the requested output and write exactly one UTF-8 JSON object to /app/result.json. Extra/missing keys, duplicate JSON keys, type coercions (including floats for integers), or wrong rows fail. Array orders are specified below. The input rows may be shuffled; sequence determines chronological order. All IDs are case-sensitive.

# Three-way invoice match and payable authorization recommendation

Determine which synthetic invoice lines pass the recorded purchase-order and goods-receipt controls. Each PO is one item line, with ordered_qty, supplier_id, unit_cents, and OPEN/CLOSED status. For each PO compute initial available quantity as min(ordered_qty, sum(quantity of POSTED receipts linked to that PO)). Ignore VOID receipts. Process invoice_lines in ascending sequence; only an APPROVED line consumes available quantity.

For each line, check these conditions in the given priority:
1. VOID status → VOID.
2. PO not found → UNKNOWN_PO.
3. PO status not OPEN → PO_CLOSED.
4. Different supplier → SUPPLIER_MISMATCH.
5. Unit cents differs → PRICE_MISMATCH.
6. Requested quantity exceeds remaining available → RECEIPT_SHORT (hold the whole line, not a partial approval).
7. Otherwise APPROVED; consume quantity, approved_cents = quantity × unit_cents.

Every non-APPROVED line has approved_cents 0. Produce the following exact object:
- decisions: [{"id":invoice-line ID,"reason":one reason above,"approved_cents":integer}], one for every line, sorted lexicographically by ID.
- remaining_po_qty: [{"id":PO ID,"quantity":integer}], one for every PO including closed POs; sort by PO ID.
- supplier_approved_cents: [{"id":supplier ID,"cents":sum of approved_cents for that supplier}], only suppliers with APPROVED lines; sort by supplier ID.

Bookkeeping exercise only; no actual money transfer.

