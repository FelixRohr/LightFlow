from __future__ import annotations

import struct

import numpy as np

from . import Output, register_output

PORT = 4048
CHUNK = 1440


def ddp_packet(seq: int, offset: int, data: bytes, push: bool) -> bytes:
    flags = 0x40 | (0x01 if push else 0)  # version 1
    return struct.pack(">BBBBIH", flags, seq & 0x0F, 0x0B, 1, offset, len(data)) + data  # RGB 8 bit, default id


@register_output("ddp")
class DDPOutput(Output):
    def send(self, ip: str, data: np.ndarray) -> None:
        raw = data.tobytes()
        seq = self.next_seq(ip, 16, 1)
        for off in range(0, len(raw), CHUNK):
            chunk = raw[off : off + CHUNK]
            self.sock.sendto(ddp_packet(seq, off, chunk, off + CHUNK >= len(raw)), (ip, PORT))
