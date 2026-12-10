from __future__ import annotations

import struct

import numpy as np

from . import Output, register_output

PORT = 6454


def artdmx(seq: int, universe: int, data: bytes) -> bytes:
    if len(data) % 2:
        data += b"\0"
    return (
        b"Art-Net\0"
        + struct.pack("<H", 0x5000)
        + struct.pack(">H", 14)
        + bytes([seq, 0, universe & 0xFF, (universe >> 8) & 0x7F])
        + struct.pack(">H", len(data))
        + data
    )


@register_output("artnet")
class ArtNetOutput(Output):
    def send(self, ip: str, data: np.ndarray) -> None:
        raw = data.tobytes()
        seq = self.next_seq(ip)
        for u in range((len(raw) + 511) // 512):
            self.sock.sendto(artdmx(seq, u, raw[u * 512 : (u + 1) * 512]), (ip, PORT))
