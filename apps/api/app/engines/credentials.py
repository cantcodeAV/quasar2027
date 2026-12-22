"""W3C Verifiable Credentials / Open Badges 3.0, signed with Ed25519 (eddsa-jcs-2022)."""

import base64
import hashlib
import json
from datetime import datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.core.config import get_settings

_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _base58(data: bytes) -> str:
    number, out = int.from_bytes(data), ""
    while number:
        number, digit = divmod(number, 58)
        out = _ALPHABET[digit] + out
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + out


def _unbase58(encoded: str) -> bytes:
    number = 0
    for char in encoded:
        number = number * 58 + _ALPHABET.index(char)
    zeros = len(encoded) - len(encoded.lstrip("1"))
    return b"\0" * zeros + number.to_bytes((number.bit_length() + 7) // 8)


@lru_cache
def _key() -> Ed25519PrivateKey:
    settings = get_settings()
    if settings.vc_signing_key:
        return Ed25519PrivateKey.from_private_bytes(base64.b64decode(settings.vc_signing_key))
    seed = hashlib.sha256(b"veriplace-vc-key:" + settings.jwt_secret.encode()).digest()
    return Ed25519PrivateKey.from_private_bytes(seed)


@lru_cache
def issuer_did() -> str:
    public = _key().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return "did:key:z" + _base58(b"\xed\x01" + public)


def _digest(document: dict[str, Any], proof: dict[str, Any]) -> bytes:
    def canonical(value: Any) -> bytes:  # equals RFC 8785 for the strings and integers used here
        text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(text.encode()).digest()

    return canonical(proof) + canonical(document)


def mint(
    *, credential_id: UUID, student_id: UUID, skill: str, evidence_type: str,
    evidence_id: UUID, issued: datetime, expires: datetime,
) -> dict[str, Any]:  # fmt: skip
    """The subject is an opaque id: the credential carries no name, college or contact details."""

    def stamp(value: datetime) -> str:
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")

    document = {
        "@context": [
            "https://www.w3.org/ns/credentials/v2",
            "https://purl.imsglobal.org/spec/ob/v3p0/context-3.0.3.json",
        ],
        "id": f"urn:uuid:{credential_id}",
        "type": ["VerifiableCredential", "OpenBadgeCredential"],
        "name": f"Verified skill: {skill}",
        "issuer": {"id": issuer_did(), "type": ["Profile"], "name": "VeriPlace"},
        "validFrom": stamp(issued),
        "validUntil": stamp(expires),
        "credentialSubject": {
            "id": f"urn:uuid:{student_id}",
            "type": ["AchievementSubject"],
            "achievement": {
                "id": f"urn:veriplace:skill:{skill.lower().replace(' ', '-')}",
                "type": ["Achievement"],
                "name": skill,
                "description": f"Demonstrated {skill} with reviewed evidence.",
                "criteria": {"narrative": f"Verified through {evidence_type}."},
            },
        },
        "evidence": [
            {"id": f"urn:uuid:{evidence_id}", "type": ["Evidence"], "name": evidence_type}
        ],
    }
    proof = {
        "type": "DataIntegrityProof",
        "cryptosuite": "eddsa-jcs-2022",
        "created": stamp(issued),
        "verificationMethod": f"{issuer_did()}#{issuer_did().removeprefix('did:key:')}",
        "proofPurpose": "assertionMethod",
        "@context": document["@context"],
    }
    signature = _key().sign(_digest(document, proof))
    return document | {"proof": proof | {"proofValue": "z" + _base58(signature)}}


def signature_is_valid(credential: dict[str, Any]) -> bool:
    """True only for an unmodified credential signed by this issuer."""
    try:
        document = {k: v for k, v in credential.items() if k != "proof"}
        proof = dict(credential["proof"])
        signature = _unbase58(proof.pop("proofValue").removeprefix("z"))
        if document["issuer"]["id"] != issuer_did():
            return False
        _key().public_key().verify(signature, _digest(document, proof))
    except (InvalidSignature, KeyError, TypeError, ValueError, AttributeError):
        return False
    return True
