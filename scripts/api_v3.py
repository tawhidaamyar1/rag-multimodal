"""Lance l'API avec le reranker v3 (expérimental), sans modifier app/.

python scripts/api_v3.py          # port 8000, à la place de l'API de Docker
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "app"))

import reranker  # noqa: E402

os.environ["RERANKER_VERSION"] = "v3"
reranker.VERSIONS = ("base", "v1", "v2", "v3")

if __name__ == "__main__":
    import uvicorn
    from api import app

    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8000)
