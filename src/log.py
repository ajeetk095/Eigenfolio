"""Central logging: one namespaced logger, configured once, never logs secrets."""
from __future__ import annotations

import logging
import os

_CONFIGURED = False


def get_logger(name: str = 'eigenfolio') -> logging.Logger:
    """Return a child of the ``eigenfolio`` logger (level via EIGENFOLIO_LOG_LEVEL)."""
    global _CONFIGURED
    root = logging.getLogger('eigenfolio')
    if not _CONFIGURED:
        level = os.environ.get('EIGENFOLIO_LOG_LEVEL', 'INFO').upper()
        root.setLevel(getattr(logging, level, logging.INFO))
        if not root.handlers:
            h = logging.StreamHandler()
            h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s'))
            root.addHandler(h)
        _CONFIGURED = True
    return root if name == 'eigenfolio' else root.getChild(name)
