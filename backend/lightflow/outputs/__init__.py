"""Output protocol plugins.

An output plugin receives a linear channel buffer (uint8) per device and puts it
on the wire. Register new protocols with ``@register_output("name")`` - either
inside this package or from a ``*.py`` file in ``<data dir>/plugins`` that
defines ``register()``/uses the decorator at import time.
"""
from __future__ import annotations

import importlib.util
import logging
import socket
from pathlib import Path

import numpy as np

log = logging.getLogger("lightflow.outputs")

OUTPUTS: dict[str, type["Output"]] = {}


def register_output(name: str):
    def deco(cls: type["Output"]) -> type["Output"]:
        cls.name = name
        OUTPUTS[name] = cls
        return cls

    return deco


class Output:
    name = ""

    def __init__(self, bind_ip: str):
        self.bind_ip = bind_ip
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.bind((bind_ip, 0))  # always leave through the user selected interface
        self.sock.setblocking(False)
        self.seq: dict[str, int] = {}

    def next_seq(self, key: str, modulo: int = 256, first: int = 1) -> int:
        s = self.seq.get(key, first - 1) + 1
        if s >= modulo:
            s = first
        self.seq[key] = s
        return s

    def send(self, ip: str, data: np.ndarray) -> None:
        """data: linear uint8 channel buffer; channel 0 == universe 0 / channel 1."""
        raise NotImplementedError

    def close(self) -> None:
        self.sock.close()


def load_plugins(plugin_dir: Path) -> None:
    if not plugin_dir.is_dir():
        return
    for f in sorted(plugin_dir.glob("*.py")):
        try:
            spec = importlib.util.spec_from_file_location(f"lightflow_plugin_{f.stem}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            log.info("loaded plugin %s", f.name)
        except Exception:
            log.exception("failed to load plugin %s", f)


from . import artnet, ddp, sacn, wled  # noqa: E402,F401
