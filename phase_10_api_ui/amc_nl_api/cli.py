"""Run the Phase 10 HTTP server (`uvicorn`)."""

from __future__ import annotations

import argparse
import os


def main() -> None:
    parser = argparse.ArgumentParser(description="AMC NL FAQ — Phase 10 API + UI")
    parser.add_argument(
        "--host",
        default=os.environ.get("AMC_NL_API_HOST", "127.0.0.1"),
        help="Bind host (env AMC_NL_API_HOST)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("AMC_NL_API_PORT", "8080")),
        help="Bind port (env AMC_NL_API_PORT)",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Dev-only auto-reload",
    )
    args = parser.parse_args()

    import uvicorn

    uvicorn.run(
        "amc_nl_api.app:create_app",
        factory=True,
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
