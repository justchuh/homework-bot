class APINotFound(Exception):
    """Ошибки с Api Яндекс практикума."""

    pass


class ValidationWarning(Exception):
    """Некритичные ошибки, которые не машают работе."""

    pass
