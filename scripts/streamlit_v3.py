"""Lance l'application avec le reranker v3 (expérimental), sans modifier app/.

streamlit run scripts/streamlit_v3.py --server.port 8503
"""
import os
import runpy
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import reranker  # noqa: E402

os.environ["RERANKER_VERSION"] = "v3"
reranker.VERSIONS = ("base", "v1", "v2", "v3")

runpy.run_path(str(APP / "streamlit_app.py"), run_name="__main__")
