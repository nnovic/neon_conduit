#!/usr/bin/env python3
"""Open the Voyage planner: a calendar of which difficulty level each drone comes at,
gate by gate, in Voyage (the levels themselves are set in edit_drones.py).

    python3 edit_voyage.py [difficulty-file]    (default: neon_conduit/difficulty.json)
"""
from neon_conduit.voyage_editor import main

if __name__ == "__main__":
    main()
