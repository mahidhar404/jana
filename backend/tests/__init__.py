"""Backend tests. Run them with pytest, never another way.

`conftest.py` points Chroma and the read model at temporary folders. A runner
that skips it (`python -m unittest`, running a file directly) writes straight
into data/chroma, the learner's real history, and that log is append-only:
three test lines once landed in day 1 that way and cannot be taken out.
"""

import sys

if "pytest" not in sys.modules:
    raise RuntimeError(
        "Run the backend tests with pytest (uv run pytest). Without conftest.py "
        "they write into data/chroma, the learner's real history."
    )
