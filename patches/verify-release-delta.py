"""Verify a serialized URALDLT1 delta reconstructs exactly the signed target."""
import hashlib
from pathlib import Path
import struct
import sys

base, delta, target = (Path(arg).read_bytes() for arg in sys.argv[1:])
assert delta[:8] == b"URALDLT1"
base_size, target_size = struct.unpack_from(">QQ", delta, 8)
assert (base_size, target_size) == (len(base), len(target))
assert delta[24:56] == hashlib.sha256(base).digest()
assert delta[56:88] == hashlib.sha256(target).digest()
operations, = struct.unpack_from(">I", delta, 88)
pos, written = 92, 0
for _ in range(operations):
    kind = delta[pos]
    pos += 1
    if kind == 0:
        offset, size = struct.unpack_from(">QI", delta, pos)
        pos += 12
        chunk = base[offset:offset + size]
    else:
        assert kind == 1
        size, = struct.unpack_from(">I", delta, pos)
        pos += 4
        chunk = delta[pos:pos + size]
        pos += size
    assert len(chunk) == size and chunk == target[written:written + size]
    written += size
assert written == len(target) and pos == len(delta)
print(f"Verified byte-exact reconstruction: {Path(sys.argv[2]).name}")
