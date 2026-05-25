from __future__ import annotations

import logging
import sys

LOGGER_NAMESPACE = "comfy_workflow"


def configure_logging(*, verbose: bool = False, quiet: bool = False) -> None:
    """
    Configure stderr logging for ``comfy_workflow`` loggers (job + runner + executor).
    Default level INFO; ``quiet`` -> WARNING; ``verbose`` -> DEBUG (overrides quiet).
    """
    if verbose:
        level = logging.DEBUG
    elif quiet:
        level = logging.WARNING
    else:
        level = logging.INFO

    root = logging.getLogger(LOGGER_NAMESPACE)
    root.setLevel(level)
    # Avoid duplicate handlers if configure_logging is called twice
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(level)
    handler.setFormatter(
        logging.Formatter("%(levelname)s [%(name)s] %(message)s"),
    )
    root.addHandler(handler)
    root.propagate = False
