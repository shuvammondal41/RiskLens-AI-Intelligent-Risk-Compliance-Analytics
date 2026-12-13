"""Response headers, including safe API errors. TLS terminates at the trusted proxy."""


def security_headers(environment: str, path: str) -> dict[str, str]:
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    }
    if path == "/docs" and environment != "production":
        # Development Swagger bootstrap only. No inline-script exception in production.
        headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src https://cdn.jsdelivr.net 'unsafe-inline'; "
            "style-src https://cdn.jsdelivr.net 'unsafe-inline'; "
            "img-src data: https://fastapi.tiangolo.com; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
    if environment == "production":
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return headers
