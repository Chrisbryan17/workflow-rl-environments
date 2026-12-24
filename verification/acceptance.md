# Validation methodology

The original 180-task synthetic suite used these gates: exact 60 task directories per domain; distinct task inputs and fixtures; parseable Harbor 1.4 configurations and separately staged solutions/verifiers; positive oracle acceptance; rejection of plausible wrong, no-op and tampered outcomes; input hashes and deterministic generation; representative capped, network-disabled Docker smokes; and independent parent checks across all 16 workflow families.

Original parent receipts (ERP/SQL and incident) are included unchanged. They cover engineering testing, not frontier-model performance, full Harbor CLI compatibility, commercial acceptance or externally audited benchmark integrity. The public release verifier checks file digests, layout, separate-verifier configuration, no-network declarations, counts, uniqueness, and preserved task bytes. It does not rerun every original behavioral outcome. The component QA scripts enable reproducibility in disposable Linux workspaces.

All test data, reference solvers and seeds included here are public. Keep them outside the agent-visible runtime; create fresh, sealed holdouts for claims about model performance or generalization.
