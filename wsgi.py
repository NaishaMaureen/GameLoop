"""Production entry point used by Gunicorn: wsgi:app."""

import os

from dotenv import load_dotenv

load_dotenv()

from app import create_app

app = create_app()

if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG") == "1" and os.environ.get("FLASK_ENV") != "production"
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8000")), debug=debug)
