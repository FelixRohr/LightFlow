"""CLI entry point."""
from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

import uvicorn

from .app import create_app


def main() -> None:
    ap = argparse.ArgumentParser(prog="lightflow", description="LightFlow lighting control server")
    ap.add_argument("--host", default=os.environ.get("LIGHTFLOW_HOST", "127.0.0.1"), help="HTTP bind address (use 0.0.0.0 for LAN access)")
    ap.add_argument("--port", type=int, default=int(os.environ.get("LIGHTFLOW_PORT", 8080)))
    ap.add_argument("--data-dir", type=Path, default=None)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(create_app(args.data_dir), host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
