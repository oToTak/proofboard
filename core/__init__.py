"""Ядро дошки: формат, сталі місця й дії (Python), розкладка й малювання (map.js, board.js, board.css). Дока: README.md."""

from .actions import ACTIONS, Action, perform, tools
from .data import Refused, check, new, view

__all__ = ["ACTIONS", "Action", "Refused", "check", "new", "perform", "tools", "view"]
