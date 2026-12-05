#!/usr/bin/env python3
"""Play Neon Conduit with Voyage cut down to its first gate, to try the victory lap (the
end of a Voyage, past its last gate) without racing all 100 gates first.

    python3 tools/play_festive.py [--fullscreen]

Pick VOYAGE, Tab skips the tutorial; past the first gate comes the victory lap. Everything
else is the game as it is.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pygame                                   # noqa: E402

from neon_conduit import game, track            # noqa: E402
from neon_conduit.app import App                # noqa: E402

GATES = 1           # the gates in this cut-down Voyage

track.VOYAGE_GATES = game.VOYAGE_GATES = GATES


def main():
    app = App(fullscreen="--fullscreen" in sys.argv)
    try:
        app.run()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
