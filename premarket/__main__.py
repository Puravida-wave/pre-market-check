from __future__ import annotations

import sys


def entry(argv):
    if argv[:1] == ["ready"]:
        # The ready check has to answer whatever state the engine is in, so it does not import it here: a check
        # file with a mistake in it would stop every other command before it could say a word.
        sys.dont_write_bytecode = True
        from premarket.launch.ready import main as ready_main
        return ready_main(argv[1:])
    from premarket.cli.cli import main
    return main(argv)


if __name__ == "__main__":
    sys.exit(entry(sys.argv[1:]))
