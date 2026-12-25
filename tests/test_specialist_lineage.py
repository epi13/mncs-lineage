from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from specialist_lineage import (
    SpecialistLineageError,
    build_specialist_generation_record,
    digest,
    validate_specialist_generation_record,
)


def _artifact(parent_model: str | None = None) -> dict[str, object]:
    envelope = {
        "max_iterations": 4,
        "maximum_context_observations": 32,
    }
    envelope["envelope_identity"] = digest(envelope)
    value: dict[str, object] = {
        "schema": "mnel-recurrent-specialist-artifact/0.1",
        "provider_id": "mnel-bounded-recurrent-specialist/0.1",
        "provider_abi": "mnel-specialist-provider-abi/0.1",
        "authority": "diagnostic-only",
        "target_role": "control.tool-family-routing",
        "artifact_identity": "",
        "model_identity": "",
        "parent_model_identity": parent_model,
        "generation_identity": digest("generation"),
        "training_dataset_identity": digest("dataset"),
        "training_spec_identity": digest("spec"),
        "checkpoint_identity": digest("checkpoint"),
        "calibration_identity": digest("calibration"),
        "operating_envelope": envelope,
        "negative_memory": ["ambiguous catalog must escalate"],
        "inherited_strategies": ["prefer schema-bound family identity"],
        "known_counterexamples": ["stale tool family"],
        "prior_failure_causes": ["role mismatch"],
    }
    model_content = dict(value)
    model_content.pop("model_identity")
    model_content.pop("artifact_identity")
    value["model_identity"] = digest(model_content)
    artifact_content = dict(value)
    artifact_content.pop("artifact_identity")
    value["artifact_identity"] = digest(artifact_content)
    return value


def _record(**kwargs):
    parent = {
        "generation_id": digest("parent-generation"),
        "model_identity": digest("parent-model"),
    }
    artifact = _artifact(parent["model_identity"])
    return build_specialist_generation_record(
        parent=parent,
        candidate_artifact=artifact,
        evaluation={
            "target_status": "PASS",
            "protected_status": "PASS",
            "evidence_epoch": 1,
            "current_epoch": 1,
        },
        contract_identity=digest("contract"),
        proposer_identity="proposer-v1",
        evaluator_identity="evaluator-v1",
        promotion_authority_identity="promoter-v1",
        rollback_target_artifact_identity=digest("parent-artifact"),
        rollback_status="READY",
        **kwargs,
    )


def test_generation_record_preserves_training_lineage_and_negative_memory() -> None:
    record = _record()
    validate_specialist_generation_record(record)
    assert record["status"] == "PROMOTED"
    assert record["candidate"]["training_dataset_identity"].startswith("sha256:")
    assert record["succession"]["authority_independent"] is True
    assert record["inheritance"]["historical_evidence_is_current"] is False
    assert (
        record["inheritance"]["negative_memory"][0]["eligible_for_promotion_evidence"]
        is False
    )
    assert record["rollback"]["test_status"] == "READY"


def test_stale_evidence_becomes_hold_unknown_and_keeps_parent_provenance() -> None:
    parent = {
        "generation_id": digest("parent-generation"),
        "model_identity": digest("parent-model"),
    }
    artifact = _artifact(parent["model_identity"])
    record = build_specialist_generation_record(
        parent=parent,
        candidate_artifact=artifact,
        evaluation={
            "target_status": "PASS",
            "protected_status": "PASS",
            "evidence_epoch": 1,
            "current_epoch": 2,
        },
        contract_identity=digest("contract"),
        proposer_identity="proposer-v1",
        evaluator_identity="evaluator-v1",
        promotion_authority_identity="promoter-v1",
        rollback_target_artifact_identity=digest("parent-artifact"),
        rollback_status="READY",
    )
    assert record["status"] == "HOLD_UNKNOWN"
    assert record["evaluation"]["target_status"] == "UNKNOWN"
    assert record["evaluation"]["reason"] == "DEPENDENCY_CHANGED"
    assert record["parent_generation_id"] == parent["generation_id"]


def test_authority_and_rollback_fail_closed() -> None:
    parent = {
        "generation_id": digest("parent-generation"),
        "model_identity": digest("parent-model"),
    }
    artifact = _artifact(parent["model_identity"])
    with pytest.raises(SpecialistLineageError):
        build_specialist_generation_record(
            parent=parent,
            candidate_artifact=artifact,
            evaluation={
                "target_status": "PASS",
                "protected_status": "PASS",
                "evidence_epoch": 1,
                "current_epoch": 1,
            },
            contract_identity=digest("contract"),
            proposer_identity="proposer-v1",
            evaluator_identity="evaluator-v1",
            promotion_authority_identity="evaluator-v1",
            rollback_target_artifact_identity=digest("parent-artifact"),
            rollback_status="READY",
        )
    with pytest.raises(SpecialistLineageError):
        build_specialist_generation_record(
            parent=parent,
            candidate_artifact=artifact,
            evaluation={
                "target_status": "PASS",
                "protected_status": "PASS",
                "evidence_epoch": 1,
                "current_epoch": 1,
            },
            contract_identity=digest("contract"),
            proposer_identity="proposer-v1",
            evaluator_identity="evaluator-v1",
            promotion_authority_identity="promoter-v1",
            rollback_target_artifact_identity=None,
            rollback_status="READY",
        )


def test_authenticated_ed25519_trust_evaluate_alignment_with_validator_rs(tmp_path: Path) -> None:
    import base64
    import hashlib
    import json
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from specialist_lineage import verify_authenticated_independence

    validator_bin = Path("/home/epi13/Documents/Projects/mncs-validator-rs/target/release/mncs-rs")
    if not validator_bin.is_file():
        pytest.skip("mncs-validator-rs release binary unavailable")

    def make_key(role: str):
        sk = Ed25519PrivateKey.generate()
        raw_pk = sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        kid = "sha256:" + hashlib.sha256(raw_pk).hexdigest()
        return sk, {
            "keyid": kid,
            "algorithm": "ed25519",
            "public_key": base64.b64encode(raw_pk).decode("ascii"),
            "roles": [role],
        }

    sk_gen, k_gen = make_key("generator")
    sk_eval, k_eval = make_key("evaluator")
    sk_prom, k_prom = make_key("promoter")

    subject_hex = hashlib.sha256(b"specialist-artifact-v1").hexdigest()
    payload_type = "application/vnd.mncs.attestation-statement.v0.2+json"
    statement = {
        "schema_version": "0.2",
        "subject": [{"name": "specialist.bin", "digest": {"sha256": subject_hex}}],
        "predicate_type": "https://mncs.dev/attestation/specialist-promotion/v0.2",
        "contract_id": "mncs.lineage.specialist/0.2",
        "environment": "test",
        "issued_at": "2026-12-24T00:00:00Z",
        "expires_at": "2027-12-24T00:00:00Z",
    }
    payload_bytes = json.dumps(statement, sort_keys=True, separators=(",", ":")).encode("utf-8")
    pae = (
        f"DSSEv1 {len(payload_type)} {payload_type} {len(payload_bytes)} ".encode("utf-8")
        + payload_bytes
    )

    def sign_envelope(keys_to_sign):
        return {
            "payloadType": payload_type,
            "payload": base64.b64encode(payload_bytes).decode("ascii"),
            "signatures": [
                {
                    "keyid": rec["keyid"],
                    "algorithm": "ed25519",
                    "sig": base64.b64encode(sk.sign(pae)).decode("ascii"),
                }
                for sk, rec in keys_to_sign
            ],
        }

    policy = {
        "schema_version": "0.2",
        "trust_domain": "mncs-lineage-test",
        "unknown_handling": "fail-closed",
        "allowed_predicate_types": ["https://mncs.dev/attestation/specialist-promotion/v0.2"],
        "minimum_signatures": 3,
        "distinct_signers": 3,
        "required_roles": ["generator", "evaluator", "promoter"],
        "minimum_independent_evaluators": 1,
        "require_generator_evaluator_separation": True,
        "keys": [k_gen, k_eval, k_prom],
        "revocations": [],
    }
    pol_path = tmp_path / "trust-policy.json"
    pol_path.write_text(json.dumps(policy), encoding="utf-8")

    # 1. Valid 3-party Ed25519 attestation -> trusted & pairwise independent
    env_path = tmp_path / "valid.dsse.json"
    env_path.write_text(
        json.dumps(sign_envelope([(sk_gen, k_gen), (sk_eval, k_eval), (sk_prom, k_prom)])),
        encoding="utf-8",
    )
    tv = verify_authenticated_independence(
        env_path,
        pol_path,
        subject_digest=subject_hex,
        contract_id="mncs.lineage.specialist/0.2",
        at="2026-12-24T12:00:00Z",
        validator_bin=validator_bin,
    )
    assert tv["authority_independent"] is True
    assert tv["proposer_keyid"] == k_gen["keyid"]
    assert tv["evaluator_keyid"] == k_eval["keyid"]
    assert tv["promoter_keyid"] == k_prom["keyid"]

    parent = {
        "generation_id": digest("parent-generation"),
        "model_identity": digest("parent-model"),
    }
    artifact = _artifact(parent["model_identity"])
    rec = build_specialist_generation_record(
        parent=parent,
        candidate_artifact=artifact,
        evaluation={
            "target_status": "PASS",
            "protected_status": "PASS",
            "evidence_epoch": 1,
            "current_epoch": 1,
        },
        contract_identity=digest("contract"),
        proposer_identity=tv["proposer_keyid"],
        evaluator_identity=tv["evaluator_keyid"],
        promotion_authority_identity=tv["promoter_keyid"],
        rollback_target_artifact_identity=digest("parent-artifact"),
        rollback_status="READY",
        trust_verification=tv,
    )
    assert rec["status"] == "PROMOTED"
    assert rec["succession"]["verification_basis"] == "mncs-validator-rs:trust-evaluate/0.2"
    assert rec["succession"]["trust_verification"]["trusted"] is True

    # 2. Overlapping evaluator & promoter role on same key fails closed!
    overlap_policy = dict(policy)
    overlap_policy["keys"] = [
        k_gen,
        {**k_eval, "roles": ["evaluator", "promoter"]},
        k_prom,
    ]
    overlap_pol_path = tmp_path / "overlap-policy.json"
    overlap_pol_path.write_text(json.dumps(overlap_policy), encoding="utf-8")
    with pytest.raises(SpecialistLineageError, match="overlap"):
        verify_authenticated_independence(
            env_path,
            overlap_pol_path,
            subject_digest=subject_hex,
            contract_id="mncs.lineage.specialist/0.2",
            at="2026-12-24T12:00:00Z",
            validator_bin=validator_bin,
        )

    # 3. Revoked promoter key fails closed!
    revoked_policy = dict(policy)
    revoked_policy["revocations"] = [{"keyid": k_prom["keyid"], "revoked_at": "2026-12-24T01:00:00Z"}]
    rev_pol_path = tmp_path / "revoked-policy.json"
    rev_pol_path.write_text(json.dumps(revoked_policy), encoding="utf-8")
    with pytest.raises(SpecialistLineageError, match="failed"):
        verify_authenticated_independence(
            env_path,
            rev_pol_path,
            subject_digest=subject_hex,
            contract_id="mncs.lineage.specialist/0.2",
            at="2026-12-24T12:00:00Z",
            validator_bin=validator_bin,
        )
