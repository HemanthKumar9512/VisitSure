"""Phase 0 check: connect to both databases and make one small real model call.

The three checks are independent, so they run at the same time.
"""
import os
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def check_postgres() -> str:
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as conn:
        return conn.execute("SHOW server_version").fetchone()[0]


def check_mongo() -> str:
    with MongoClient(os.environ["MONGODB_URL"], serverSelectionTimeoutMS=5000) as client:
        return client.server_info()["version"]


def check_gemini() -> str:
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("GOOGLE_API_KEY is empty in .env")
    from langchain_google_genai import ChatGoogleGenerativeAI

    model = os.environ["LLM_MODEL"]
    llm = ChatGoogleGenerativeAI(model=model, timeout=30, max_retries=1)
    return f"{model} replied: {llm.invoke('Reply with the single word: ready').text.strip()}"


def run_check(name: str, check: Callable[[], str]) -> bool:
    try:
        print(f"PASS  {name}: {check()}")
        return True
    except Exception as error:
        print(f"FAIL  {name}: {type(error).__name__}: {str(error)[:300]}")
        return False


if __name__ == "__main__":
    checks = {"PostgreSQL": check_postgres, "MongoDB": check_mongo, "Gemini": check_gemini}
    with ThreadPoolExecutor() as pool:
        results = list(pool.map(run_check, checks.keys(), checks.values()))
    sys.exit(0 if all(results) else 1)
