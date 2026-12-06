#!/usr/bin/env python3
"""Open the drone difficulty editor: the difficulty levels of the drones on the random
track (for now, the stingers' packs), with a live preview.

    python3 edit_drones.py [difficulty-file]    (default: neon_conduit/difficulty.json)
"""
from neon_conduit.drone_editor import main

if __name__ == "__main__":
    main()
