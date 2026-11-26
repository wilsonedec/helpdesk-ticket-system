"""Errors that make sense to the user. `status` is the HTTP code the routes send back."""


class ServiceError(Exception):
    status = 400

    def __init__(self, message, status=None):
        super().__init__(message)
        self.message = message
        if status is not None:
            self.status = status


class ValidationError(ServiceError):
    status = 400


class AuthError(ServiceError):
    status = 401


class PermissionDenied(ServiceError):
    status = 403


class NotFoundError(ServiceError):
    status = 404


class ConflictError(ServiceError):
    status = 409


class TooManyAttempts(ServiceError):
    status = 429
