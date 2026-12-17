"""HR & Attendance RAG Chatbot backend package."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Allow Windows venv-bundled msvc-runtime DLLs (needed by onnxruntime) to resolve cleanly.
if sys.platform == "win32" and hasattr(os, "add_dll_directory"):
    for _dll_dir in (Path(sys.prefix), Path(sys.prefix) / "Scripts"):
        if _dll_dir.is_dir():
            os.add_dll_directory(str(_dll_dir))
