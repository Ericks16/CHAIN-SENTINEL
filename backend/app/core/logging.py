import logging


def configure_logging(level: str) -> None:
    """Basic logging. Never log API keys or request headers."""
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )
    # httpx logs full request URLs at INFO; keep it quiet so query strings never leak.
    logging.getLogger("httpx").setLevel(logging.WARNING)
