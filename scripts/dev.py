#!/usr/bin/env python3
"""Käynnistä oikea hallinta simuloiduilla GPU-palveluilla vain loopbackiin."""

import argparse
import os
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Käytä porttia väliltä 1024–65535.")

    import uvicorn
    from launcher.config import Settings
    from launcher.demo import DemoManager
    from launcher.web import create_app

    password = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(18)
    if len(password) < 16:
        parser.error("DEMO_PASSWORD: vähintään 16 merkkiä.")
    with TemporaryDirectory(prefix="gpu-studio-demo-") as directory:
        settings = Settings(password=password, api_key=secrets.token_urlsafe(32),
                            session_secret=secrets.token_urlsafe(32), data_dir=Path(directory),
                            catalog_path=ROOT / "config/models.json")
        manager = DemoManager(settings)
        print(f"\nEsikatselu: http://127.0.0.1:{args.port}", flush=True)
        print(f"Esikatselun salasana: {password}", flush=True)
        print("Ei Dockeria, mallilatauksia tai oikeita API-vastauksia. Lopeta Ctrl+C.\n", flush=True)
        try:
            uvicorn.run(create_app(settings, manager), host="127.0.0.1", port=args.port,
                        access_log=False, proxy_headers=False)
        finally:
            # Anna simuloidun työn päättyä ennen tilapäishakemiston poistamista.
            manager.close()


if __name__ == "__main__":
    main()
