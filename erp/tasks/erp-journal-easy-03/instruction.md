This is a fictional ERP ledger for a single simulated company. All records are synthetic, monetary amounts are integer minor currency units (cents), and all quantities are integers. You have only a read-only-analysis role. Use the records in /app/world.json; do not modify that file. Do not network, create real payment instructions, or write to a production system. Derive the requested output and write exactly one UTF-8 JSON object to /app/result.json. Extra/missing keys, duplicate JSON keys, type coercions (including floats for integers), or wrong rows fail. Array orders are specified below. The input rows may be shuffled; sequence determines chronological order. All IDs are case-sensitive.

# Accounts-payable journal quality and audit exception control

Validate posting proposals against source_events. Each source event has an immutable id, vendor_id, amount_cents and type; journal proposals contain source_id, vendor_id, status, a sequence, and debit/credit lines. Evaluate journals in ascending sequence. A valid source is accepted at most once; rejected or void journals do not reserve it.

Use the following precedence and report one reason per journal:
1. VOID → VOID.
2. Unknown source_id → UNKNOWN_SOURCE.
3. Wrong vendor_id → VENDOR_MISMATCH.
4. Source already accepted earlier → DUPLICATE_SOURCE.
5. Total debit != total credit OR any line has negative value or has both sides positive or neither side positive → UNBALANCED.
6. Require at least one debit and credit line. For source type INVOICE, all debit lines must use EXPENSE and credit lines PAYABLE. For PAYMENT, debit PAYABLE, credit BANK. For CREDIT, debit PAYABLE, credit EXPENSE. Otherwise ACCOUNT_MISMATCH.
7. Even if balanced, if total debit differs from immutable source amount, AMOUNT_MISMATCH.
8. Otherwise ACCEPTED; reserve source ID. Signed AP change is +amount for INVOICE and -amount for PAYMENT/CREDIT.

Every rejected or VOID journal has ap_change_cents = 0. Output only:
- journals: [{"id":journal ID,"reason":one listed reason,"ap_change_cents":signed integer}], sorted by journal ID.
- vendor_ap_change_cents: [{"id":vendor ID,"cents":signed net AP change}] for vendors with at least one ACCEPTED entry, including zero net, sorted by vendor ID.
- total_ap_change_cents: signed sum of all AP changes.

Do not post anything. This is a fictional audit report.

