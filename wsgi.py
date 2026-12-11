"""WSGI entrypoint for PythonAnywhere, Gunicorn, and uWSGI."""

from app import app as application

if __name__ == "__main__":
    application.run()
