This is a fictional ERP ledger for a single simulated company. All records are synthetic, monetary amounts are integer minor currency units (cents), and all quantities are integers. You have only a read-only-analysis role. Use the records in /app/world.json; do not modify that file. Do not network, create real payment instructions, or write to a production system. Derive the requested output and write exactly one UTF-8 JSON object to /app/result.json. Extra/missing keys, duplicate JSON keys, type coercions (including floats for integers), or wrong rows fail. Array orders are specified below. The input rows may be shuffled; sequence determines chronological order. All IDs are case-sensitive.

# Payment allocation and outstanding vendor balance

Allocate the already-recorded synthetic remittance events to invoice balances. All invoices use world.base_currency (calculation units are its cents). Each invoice starts with opening_cents. Process payments in sequence. No cross-vendor, cross-invoice, or cross-currency automatic reallocation.

Check each event in this priority:
- VOID: reason VOID, applied and unapplied both 0.
- Invoice not found: UNKNOWN_INVOICE.
- Supplier differs from specified invoice: SUPPLIER_MISMATCH.
- Currency differs: CURRENCY_MISMATCH.
- Invoice remaining balance is zero: ALREADY_SETTLED.
- Otherwise allocate min(amount_cents, remaining). Reduce the remaining invoice balance by that amount. APPLIED if entire amount applied, OVERPAYMENT if excess remains.
For every non-VOID event, unapplied = amount - applied; rejected events apply 0.

Write the exact JSON:
- payments: [{"id":payment ID,"reason":one listed reason,"applied_cents":integer,"unapplied_cents":integer}], sorted by payment ID.
- open_invoice_cents: [{"id":invoice ID,"cents":remaining integer}], all invoices including settled zero balances, sorted by invoice ID.
- total_applied_cents: sum of applied_cents in the base currency.

This is accounting reconciliation, not authorization to initiate payments.

