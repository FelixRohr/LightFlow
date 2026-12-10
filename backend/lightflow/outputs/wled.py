"""WLED UDP realtime (DNRGB) - the "WLED Sync" transport on port 21324."""
from __future__ import annotations

import numpy as np

from . import Output, register_output

PORT = 21324
LEDS_PER_PACKET = 489


@register_output("wled")
class WledOutput(Output):
    def send(self, ip: str, data: np.ndarray) -> None:
        raw = data.tobytes()
        n_leds = len(raw) // 3
        for start in range(0, n_leds, LEDS_PER_PACKET):
            chunk = raw[start * 3 : (start + LEDS_PER_PACKET) * 3]
            hdr = bytes([4, 2, (start >> 8) & 0xFF, start & 0xFF])  # DNRGB, 2 s realtime timeout
            self.sock.sendto(hdr + chunk, (ip, PORT))
