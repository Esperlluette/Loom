import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import uvicorn

uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=False)
