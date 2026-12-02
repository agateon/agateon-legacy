"""Agateon v0.9.0 Product Surfaces: Local HTTP API, MCP Server, and Standalone Web UI."""

from __future__ import annotations

from agate.interfaces.http_api import LocalRuntimeHttpServer, RuntimeHttpController
from agate.interfaces.mcp_server import MCP_TOOLS_CATALOG, AgateMcpServer
from agate.interfaces.web_ui import render_task_dashboard_html

__all__ = [
    "MCP_TOOLS_CATALOG",
    "AgateMcpServer",
    "LocalRuntimeHttpServer",
    "RuntimeHttpController",
    "render_task_dashboard_html",
]
