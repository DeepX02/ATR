"""WSGI entry point for the Automated Ticket Assignment and Routing System."""

from backend.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
