"""Command line: python -m sitegen build | check | serve"""

from __future__ import annotations

import argparse
import functools
import http.server
import sys
from pathlib import Path

from .build import build_site
from .checks import check_site, read_site
from .model import DataError, load_site


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sitegen", description="Build a static site from one JSON file.")
    parser.add_argument("command", choices=["build", "check", "serve"])
    parser.add_argument("--data", default="data/site.json", help="path to the data file")
    parser.add_argument("--out", default="dist", help="output folder")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    try:
        if args.command in ("build", "check"):
            site = build_site(args.data, args.out)
            pages = read_site(Path(args.out))
            print(f"Built {len(pages)} pages into {args.out}/")
        if args.command == "check":
            problems = check_site(args.out, site.base_url)
            for problem in problems:
                print(f"  {problem}")
            if problems:
                print(f"{len(problems)} problem(s). Fix them before publishing.")
                return 1
            print("All checks passed.")
        if args.command == "serve":
            load_site(args.data)
            build_site(args.data, args.out)
            handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=args.out)
            print(f"Serving {args.out}/ at http://localhost:{args.port} (Ctrl+C to stop)")
            http.server.ThreadingHTTPServer(("localhost", args.port), handler).serve_forever()
    except DataError as error:
        print(f"Data error: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
