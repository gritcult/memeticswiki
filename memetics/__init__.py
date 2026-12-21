"""Shared measures for the memetics research programme.

Every result in the ledger is computed with this library at a stated version,
so that results from different operators can be compared. The definitions are
in docs/MEASURES.md; a change to any of them is a new version.

Python 3.9 or later, standard library only.
"""

__version__ = "0.1.0"

from .similarity import sim, words  # noqa: E402,F401
from .io import load, check_lineage, check_frequencies  # noqa: E402,F401
from .measures import fidelity, attraction, spread, recovery, nearest_earlier, strip  # noqa: E402,F401
from .selection import fit_test, price, neutral_frequencies  # noqa: E402,F401  (memetics.selection is the module)
