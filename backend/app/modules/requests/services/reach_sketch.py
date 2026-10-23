"""Keyed, mergeable cardinality sketch; no individual address is retained."""

import hashlib
import hmac
import math
from ipaddress import ip_address


REGISTERS = 1024
PRECISION = 10


class ReachSketch:
    def __init__(self, registers: bytes | None = None) -> None:
        if registers is not None and len(registers) != REGISTERS:
            raise ValueError('Invalid reach sketch size')
        self.registers = bytearray(registers or bytes(REGISTERS))

    def add(self, address: str, key: bytes) -> bool:
        try:
            packed = ip_address(address).packed
        except ValueError:
            return False
        digest = hmac.digest(key, packed, 'sha256')
        value = int.from_bytes(digest[:8], 'big')
        index = value >> (64 - PRECISION)
        remaining = value & ((1 << (64 - PRECISION)) - 1)
        rank = (64 - PRECISION - remaining.bit_length() + 1) if remaining else 64 - PRECISION + 1
        self.registers[index] = max(self.registers[index], rank)
        return True

    def merge(self, other: 'ReachSketch') -> None:
        for index, value in enumerate(other.registers):
            if value > self.registers[index]:
                self.registers[index] = value

    def estimate(self) -> int:
        zeroes = self.registers.count(0)
        if zeroes == REGISTERS:
            return 0
        alpha = 0.7213 / (1 + 1.079 / REGISTERS)
        raw = alpha * REGISTERS * REGISTERS / sum(2.0 ** -value for value in self.registers)
        if raw <= 2.5 * REGISTERS and zeroes:
            raw = REGISTERS * math.log(REGISTERS / zeroes)
        return max(1, round(raw))

    def bytes(self) -> bytes:
        return bytes(self.registers)


def reach_key(secret: str) -> bytes:
    return hmac.digest(secret.encode('utf-8'), b'sentinel-reach-sketch-v1', 'sha256')


def key_id(key: bytes) -> str:
    return hashlib.sha256(key).hexdigest()[:16]
