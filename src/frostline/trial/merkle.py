"""A Merkle hash tree as in RFC 6962, section 2.1 (plan 6.9).

Leaves are hashed as SHA-256(0x00 || data) and inner nodes as SHA-256(0x01 || left || right), so
a leaf can never pass for an inner node. A tree of n > 1 leaves splits at k, the largest power of
two below n; the tree of no leaves has the hash of the empty string. An audit path follows RFC
6962, section 2.1.1, and its check is the algorithm of RFC 9162, section 2.1.3.2, so anyone can
check a revealed entry with any RFC 6962 implementation.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

EMPTY_ROOT = hashlib.sha256(b"").digest()


def leaf_hash(data: bytes) -> bytes:
    return hashlib.sha256(b"\x00" + data).digest()


def node_hash(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


def _split(n: int) -> int:
    """The largest power of two below n (n > 1)."""
    k = 1
    while k * 2 < n:
        k *= 2
    return k


def root_from_leaf_hashes(hashes: Sequence[bytes]) -> bytes:
    n = len(hashes)
    if n == 0:
        return EMPTY_ROOT
    if n == 1:
        return hashes[0]
    k = _split(n)
    return node_hash(root_from_leaf_hashes(hashes[:k]), root_from_leaf_hashes(hashes[k:]))


def root(leaves: Sequence[bytes]) -> bytes:
    """The root of the tree whose leaves are these data, in this order."""
    return root_from_leaf_hashes([leaf_hash(d) for d in leaves])


def audit_path(index: int, hashes: Sequence[bytes]) -> list[bytes]:
    """The sibling hashes from the leaf at `index` up to the root (RFC 6962, 2.1.1)."""
    n = len(hashes)
    if not 0 <= index < n:
        raise IndexError(f"leaf {index} is outside a tree of {n}")
    if n == 1:
        return []
    k = _split(n)
    if index < k:
        return audit_path(index, hashes[:k]) + [root_from_leaf_hashes(hashes[k:])]
    return audit_path(index - k, hashes[k:]) + [root_from_leaf_hashes(hashes[:k])]


def verify_inclusion(
    leaf: bytes, index: int, size: int, path: Sequence[bytes], expected_root: bytes
) -> bool:
    """Whether `leaf` (a leaf hash) sits at `index` of the tree of `size` with this root."""
    if not 0 <= index < size:
        return False
    fn, sn = index, size - 1
    r = leaf
    for p in path:
        if sn == 0:
            return False
        if fn & 1 or fn == sn:
            r = node_hash(p, r)
            while not fn & 1 and fn != 0:
                fn >>= 1
                sn >>= 1
        else:
            r = node_hash(r, p)
        fn >>= 1
        sn >>= 1
    return sn == 0 and r == expected_root
