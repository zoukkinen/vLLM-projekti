"""English app messages with optional translation metadata for the browser."""


class Message(str):
    """Keep string behavior for logs, exceptions and existing API callers."""

    def __new__(cls, key, template, **params):
        return cls.from_text(key, template.format(**params), params)

    @classmethod
    def from_text(cls, key, text, params):
        instance = super().__new__(cls, text)
        instance.key = key
        instance.params = params
        return instance


def message_fields(value, prefix, redact=str):
    if not isinstance(value, Message):
        return {}
    return {
        f"{prefix}_key": value.key,
        f"{prefix}_params": {
            name: redact(param) if isinstance(param, str) else param
            for name, param in value.params.items()
        },
    }


def exception_message(error):
    # Application errors have a single Message argument. Library exceptions
    # retain their original format and are exposed only as diagnostic text.
    if len(error.args) == 1 and isinstance(error.args[0], Message):
        return error.args[0]
    return str(error)


def redact_error(error, redact, extra=""):
    value = exception_message(error)
    if extra or not isinstance(value, Message):
        return redact(f"{error}{extra}")
    params = message_fields(value, "error", redact)["error_params"]
    return Message.from_text(value.key, redact(value), params)
