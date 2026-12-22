"""The one exception type that the CLI shows to the user as a plain message."""


class OptimizerError(Exception):
    """Something went wrong that the user can understand and act on."""
