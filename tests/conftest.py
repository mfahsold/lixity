import io
import os
from collections.abc import Iterator

import pytest

# Ensure local test servers and workers on 127.0.0.1/localhost are never intercepted
# by an environment proxy when running test suites.
for key in ("NO_PROXY", "no_proxy"):
    current = os.environ.get(key, "")
    additions = [entry for entry in ("127.0.0.1", "localhost", "::1") if entry not in current]
    if additions:
        os.environ[key] = f"{current},{','.join(additions)}".strip(",")


@pytest.fixture
def recorded() -> Iterator[io.StringIO]:
    """Capture speech diagnostics and restore the configured logger afterwards."""
    from lixity import log

    stream = io.StringIO()
    logger = log.get_logger()
    handlers, level = list(logger.handlers), logger.level
    log.configure(stream=stream, level="INFO", force=True)
    try:
        yield stream
    finally:
        logger.handlers = handlers
        logger.setLevel(level)
