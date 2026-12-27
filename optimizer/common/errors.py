"""The one exception type that the CLI shows to the user as a plain message."""


class OptimizerError(Exception):
    """Something went wrong that the user can understand and act on."""


class InvalidReplyError(OptimizerError):
    """The LLM answered, but the answer is not usable. Asking again can help."""
