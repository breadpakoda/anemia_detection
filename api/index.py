"""Vercel entrypoint for the ClearSight Flask application."""

from app import app


# Vercel detects this WSGI application as the serverless function handler.
