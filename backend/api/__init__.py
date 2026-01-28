"""
API module for AI Digital Human System
"""

from .routes import router
from .websocket import websocket_router

__all__ = ["router", "websocket_router"]
