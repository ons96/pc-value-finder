"""Run pcvalue commands with `python -m pcvalue [solve|recommend|refresh]`."""

from __future__ import annotations

import sys


def main(argv=None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "recommend":
        from pcvalue.recommend import main as recommend_main
        recommend_main(args[1:])
        return
    if args and args[0] == "refresh":
        from pcvalue.refresh import main as refresh_main
        refresh_main(args[1:])
        return
    if args and args[0] == "solve":
        args = args[1:]
    sys.argv = [sys.argv[0], *args]
    from pcvalue.solve import main as solve_main
    solve_main()


if __name__ == "__main__":
    main()
