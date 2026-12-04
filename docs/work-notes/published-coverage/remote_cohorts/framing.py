"""Length-prefixed compressed JSON frames on an already authenticated child pipe."""
import gzip
import json
import struct

MAX_FRAME = 96 * 1024 * 1024


def send(pipe, value):
    body = gzip.compress(json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                                    allow_nan=False).encode(), compresslevel=1, mtime=0)
    if len(body) > MAX_FRAME:
        raise ValueError("oversize cohort response")
    pipe.write(struct.pack(">I", len(body)) + body)
    pipe.flush()
    return 4 + len(body)


def receive(pipe):
    header = pipe.read(4)
    if len(header) != 4:
        raise EOFError("cohort worker closed the response pipe")
    size = struct.unpack(">I", header)[0]
    if not 0 < size <= MAX_FRAME:
        raise ValueError("oversize cohort request")
    body = pipe.read(size)
    if len(body) != size:
        raise EOFError("incomplete cohort response")
    decoded = gzip.decompress(body)
    if len(decoded) > 8 * MAX_FRAME:
        raise ValueError("oversize uncompressed cohort response")
    return json.loads(decoded), size + 4
