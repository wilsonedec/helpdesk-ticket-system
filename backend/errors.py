"""Errors that make sense to the user. `status` is the HTTP code the routes send back."""


class ServiceError(Exception):
    """The base of every error a person can understand. It carries a message for the person and the status code for the web route."""
    status = 400

    def __init__(self, message, status=None):
        super().__init__(message)
        self.message = message
        if status is not None:
            self.status = status


class ValidationError(ServiceError):
    """The person typed something that is not allowed: a wrong format, too long, or missing."""
    status = 400


class AuthError(ServiceError):
    """The login failed, or the person is not logged in."""
    status = 401


class PermissionDenied(ServiceError):
    """The person is logged in but is not allowed to do this."""
    status = 403


class NotFoundError(ServiceError):
    """What the person asked for does not exist."""
    status = 404


class ConflictError(ServiceError):
    """The request clashes with how things are now, for example it already exists or it is already done."""
    status = 409


class TooManyAttempts(ServiceError):
    """The person asked too many times. They must wait before trying again."""
    status = 429
