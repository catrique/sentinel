import uvicorn

from app.core.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        'app.main:app',
        host=settings.api_host,
        port=settings.api_port,
        # Preserve the socket peer: only ClientIPResolver may trust headers.
        proxy_headers=False,
        # Access logs include the query string, which may contain credentials.
        access_log=False,
    )


if __name__ == '__main__':
    main()
