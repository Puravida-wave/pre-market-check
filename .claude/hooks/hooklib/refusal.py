"""How a decision of the guard says no. `block` ends the decision at once, as `sys.exit(2)` did in the single script: a Refusal is a
SystemExit, so no `except Exception` between a decision and the hook's main can swallow it, and one that nothing catches still leaves the
program with exit code 2, which blocks the call (exit code 1 would block nothing)."""

BLOCKED = "Blocked by the guard hook: "


class Refusal(SystemExit):
    """The call is refused. `message` is the reason the agent is shown, and the reason the log keeps."""

    def __init__(self, message):
        super().__init__(2)
        self.message = message


def block(message):
    """Refuse the call with this reason. Never returns."""
    raise Refusal(message)
