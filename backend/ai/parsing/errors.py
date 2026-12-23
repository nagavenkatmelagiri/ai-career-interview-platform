class ResumeParseError(Exception):
    """A resume that cannot be parsed. `message` is safe to show to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message
