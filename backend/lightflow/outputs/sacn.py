"""sACN / E1.31 unicast. LightFlow universe 0 is sACN universe 1."""
from __future__ import annotations

import struct
import uuid

import numpy as np

from . import Output, register_output

PORT = 5568
CID = uuid.uuid5(uuid.NAMESPACE_DNS, "lightflow").bytes
SOURCE = b"LightFlow".ljust(64, b"\0")


def e131_packet(seq: int, universe: int, data: bytes, priority: int = 100) -> bytes:
    n = len(data)
    dmp_len = 10 + 1 + n
    framing_len = 77 + dmp_len
    root_len = 22 + framing_len
    return (
        struct.pack(">HH", 0x0010, 0)
        + b"ASC-E1.17\0\0\0"
        + struct.pack(">HI", 0x7000 | root_len, 4)
        + CID
        + struct.pack(">HI", 0x7000 | framing_len, 2)
        + SOURCE
        + struct.pack(">BHBBH", priority, 0, seq, 0, universe)
        + struct.pack(">HBBHHH", 0x7000 | dmp_len, 2, 0xA1, 0, 1, 1 + n)
        + b"\0"
        + data
    )


@register_output("sacn")
class SacnOutput(Output):
    def send(self, ip: str, data: np.ndarray) -> None:
        raw = data.tobytes()
        seq = self.next_seq(ip)
        for u in range((len(raw) + 511) // 512):
            chunk = raw[u * 512 : (u + 1) * 512]
            self.sock.sendto(e131_packet(seq, u + 1, chunk), (ip, PORT))
