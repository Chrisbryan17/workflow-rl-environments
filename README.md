# WorkflowRL — 180 Synthetic RL Environments

A reproducible, source-available engineering portfolio for agent evaluation across business operations and benign software workflows. Built with deterministic synthetic fixtures, independent reference solutions, explicit reward contracts, and tests designed to reject incorrect or fabricated results.

## Scope

| Domain | Tasks | Workflow families | Engineering evidence |
|---|---:|---:|---|
| ERP reconciliation | 60 | 5 | 2,699 transaction decisions; 120 positive and 780 negative entrypoint evaluations |
| Software incident recovery | 60 | 5 | 60 oracle repairs; 1,132 trusted behavioral probes; 540 negative controls; 60 behavioral mutations and 60 symlink controls |
| SQL analytics | 60 | 6 | 240 SQLite fixtures; 60 gold checks; 600 generic negative controls; 98 semantic mutants; 3 resource-limit checks |

**180 tasks, 16 workflow families, three structural difficulty levels.** The suite uses the documented Harbor 1.4 task structure. No real employer/customer data, live-service credentials, or protected project code was used.

## Design

- Distinct task inputs, reference solvers and independent deterministic verifiers.
- Agent images contain only their environment. Solutions and tests are separate; the incident verifier checks transferred artifacts as data without executing agent-supplied code.
- ERP graders check exact results and accounting conservation; SQL graders run a single bounded read-only statement across independent fixtures; incident graders check immutable evidence and repaired state plus unseen behavioral probes.
- Reproducible task generators, manifests, QA receipts and individual run instructions are included.

## Reproduce

Use an isolated Linux workspace with Python 3.11+ and standard library. Start by verifying released file checksums and task layout:

```sh
python3 -B verification/verify_release.py
sha256sum -c SHA256SUMS
```

- [ERP reconciliation](erp/README.md)
- [Incident recovery](incident/README.md)
- [SQL analytics](sql/README.md)
- [Validation methodology](verification/acceptance.md)

Refer to the component READMEs for reproducibility and QA commands. The original component QA ran reference checks and negative controls, and representative isolated network-disabled Docker smokes. The parent independently checked manifests and reran one representative task from each of 16 families: 48 gold, no-op and mutation outcomes matched expectations.

## Important limitations

This is a **public evaluation corpus, not a blind benchmark or trained model**. Reference solutions, fixture seeds and verifier tests are now visible in the repository. For an unbiased evaluation, regenerate distinct unseen tasks and seal new verification data; do not expose reference artifacts to agents. Difficulty labels are structural, not empirically calibrated model pass rates. A full Harbor CLI run, dedicated incident verifier image build, frontier-model calibration, and buyer acceptance remain unverified. The included receipts document the original engineering tests, not live-model results.

## License

Source available under the [Christopher Bryan Evaluation-Only Source-Available License v1.0](LICENSE). You may read, download and run the covered material for your own noncommercial evaluation. Commercial use, redistribution, modification, model training and inclusion in AI training/evaluation datasets require prior written permission, subject to GitHub or other independent platform/legal rights as set out in the license. This is not an OSI-approved open-source license. [NOTICE.md](NOTICE.md) describes coverage and third-party dependencies.

Repository owner: [Christopher Bryan](https://github.com/Chrisbryan17).
