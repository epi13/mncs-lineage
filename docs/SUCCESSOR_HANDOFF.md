# Bounded Successor Handoff (`mncs.lineage.successor-record/1`)

`bin/mncs-lineage handoff` (`native/lineage/native/succession_handoff.mncs`, `applications/handoff.json`) consumes real candidate evidence from `mncs-learn` (`mncs.learn.producer-receipt/1`) and `mncs-models` (`mncs.models.learn-handoff/1`) and evaluates generational succession disposition against an independently controlled `mncs-rights-provenance` authority pin (`MNCS_SUCCESSION_AUTHORITY_PIN`).

## Ownership & Authority Separation

- `mncs-rights-provenance` owns exact-effect rights evaluation and authority pin issuance (`mncs.rights.authority-pin/1`).
- `mncs-learn` owns training and full-artifact producer receipts (`mncs.learn.producer-receipt/1`).
- `mncs-models` owns model structure, composition, and handoff verification (`mncs.models.learn-handoff/1`).
- `mncs-lineage` owns generational succession binding, inheritance allowlist enforcement, authority independence, dependency invalidation, rollback verification, and promotion disposition.

A Learn receipt authorizing `permitted_use: "learn"` is never sufficient for succession. `bin/mncs-lineage handoff` requires an independent `MNCS_SUCCESSION_AUTHORITY_PIN` with `permitted_use: "promote"`, `outcome: "Proceed"`, fresh validity bounds `[valid_from, valid_until)` at evaluation time, and matching `snapshot_digest`, `participant`, and `dataset_digest`. Without that independent pin, custody remains `UNKNOWN` (`HOLD_UNKNOWN`).

## Candidate Binding & Invalidation

`bound_candidate_identity` hashes the complete `artifact_sha256`, model structure (`ndim`, `nclasses`, `composed`), parent generation & model identities, processor revision, `dataset_digest`, `policy_id`, `snapshot_digest`, `contract_identity`, `corpus_identity`, `evaluation_procedure_identity`, and `rollback_target_artifact_identity`. Identical inputs replay byte-for-byte; changing any single dependency produces a distinct identity. Inherited artifacts are checked against `declared_allowlist` and always marked `historical_evidence_is_current: false` and `eligible_for_promotion_evidence: false`.
