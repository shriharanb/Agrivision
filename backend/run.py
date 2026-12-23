import uvicorn
import os
import sys

if __name__ == "__main__":
    if sys.platform == "win32":
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        if hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8')
    # Ensure environment variables are loaded if needed
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
