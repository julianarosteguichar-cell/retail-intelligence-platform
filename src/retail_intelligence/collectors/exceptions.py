"""Classified collector failures safe for orchestration and CLI reporting."""


class CollectorError(RuntimeError):
    category = "collector"


class CollectorConfigurationError(CollectorError):
    category = "configuration"


class CollectorAuthenticationError(CollectorError):
    category = "authentication"


class CollectorRequestError(CollectorError):
    category = "request"


class CollectorRateLimitError(CollectorError):
    category = "rate_limit"


class CollectorNetworkError(CollectorError):
    category = "network"


class CollectorResponseError(CollectorError):
    category = "response"
