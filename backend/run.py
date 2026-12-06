from __future__ import annotations

from app import create_app
from app.config.settings import AppSettings

app = create_app()

if __name__ == "__main__":
    settings = AppSettings()
    app.run(host=settings.host, port=settings.port, debug=settings.debug)
