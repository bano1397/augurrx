"""Every test run uses its own throwaway SQLite database and never reads .env or calls paid APIs."""
import os
import tempfile

_DB = os.path.join(tempfile.mkdtemp(prefix="augurrx-test-"), "test.sqlite")
os.environ["DATABASE_URL"] = "sqlite:///" + _DB
os.environ["VERCEL"] = "1"  # api/index.py: don't load a local .env
os.environ.pop("ANTHROPIC_API_KEY", None)
