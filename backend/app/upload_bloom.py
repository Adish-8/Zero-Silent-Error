import hashlib
import math
from collections.abc import Iterator


class BloomFilter:
    capacity = 10_000
    false_positive_rate = 0.005

    def __init__(self, bits: bytes | bytearray | None = None):
        bit_count = math.ceil(
            -self.capacity * math.log(self.false_positive_rate) / math.log(2) ** 2
        )
        self._bit_count = bit_count
        self._hash_count = max(1, round(bit_count / self.capacity * math.log(2)))
        self._bits = bytearray(bits) if bits is not None else bytearray(self.byte_length())
        if len(self._bits) != self.byte_length():
            raise ValueError("Persisted upload Bloom filter has an invalid bit array length.")

    @classmethod
    def byte_length(cls) -> int:
        bit_count = math.ceil(
            -cls.capacity * math.log(cls.false_positive_rate) / math.log(2) ** 2
        )
        return math.ceil(bit_count / 8)

    def add(self, value: bytes) -> None:
        for index in self._indexes(value):
            self._bits[index // 8] |= 1 << (index % 8)

    def might_contain(self, value: bytes) -> bool:
        return all(
            self._bits[index // 8] & (1 << (index % 8))
            for index in self._indexes(value)
        )

    def to_bytes(self) -> bytes:
        return bytes(self._bits)

    def _indexes(self, value: bytes) -> Iterator[int]:
        digest = hashlib.sha256(value).digest()
        first = int.from_bytes(digest[:16], "big")
        second = int.from_bytes(digest[16:], "big") | 1
        return (
            (first + number * second) % self._bit_count
            for number in range(self._hash_count)
        )
