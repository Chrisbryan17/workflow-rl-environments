This is a fictional ERP ledger for a single simulated company. All records are synthetic, monetary amounts are integer minor currency units (cents), and all quantities are integers. You have only a read-only-analysis role. Use the records in /app/world.json; do not modify that file. Do not network, create real payment instructions, or write to a production system. Derive the requested output and write exactly one UTF-8 JSON object to /app/result.json. Extra/missing keys, duplicate JSON keys, type coercions (including floats for integers), or wrong rows fail. Array orders are specified below. The input rows may be shuffled; sequence determines chronological order. All IDs are case-sensitive.

# Inventory movement ledger and physical count reconciliation

Initialize stock for every (sku,bin) from opening_stock. All movement keys refer to existing SKU-bin pairs. Process movements ascending sequence.

VOID status always yields reason VOID, no changes. Otherwise:
- RECEIVE adds quantity to to_bin. Reason POSTED.
- ISSUE or WRITEOFF subtracts quantity from from_bin only if enough stock exists; if stock is insufficient return INSUFFICIENT_STOCK without any change. If enough stock, POSTED.
- TRANSFER: first reject identical from_bin and to_bin with SAME_BIN; otherwise if source has insufficient stock return INSUFFICIENT_STOCK. If valid, subtract quantity from source and add to destination atomically, reason POSTED.
- COUNT: set to_bin stock to the counted quantity (can be zero). Report variance = count quantity minus prior on-hand, reason POSTED.
For every type except a non-VOID COUNT, count_variance_qty = 0. A rejected or void movement must not alter stock. Never let stock fall negative.

Write:
- movements: [{"id":movement ID,"reason":POSTED|VOID|INSUFFICIENT_STOCK|SAME_BIN,"count_variance_qty":signed integer}], sorted by ID.
- closing_stock: [{"sku":SKU,"bin":bin,"quantity":integer}], all original SKU/bin pairs including zeros sorted lexicographically by (sku,bin).
- total_stock_qty: sum of all closing quantities.

