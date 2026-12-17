"""Make one safe Groq chat request and report configuration/status only."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from groq import APIStatusError, AuthenticationError, Groq

ROOT_DIR = Path(__file__).resolve().parent
ENV_PATH = ROOT_DIR / ".env"


def main() -> int:
    env_exists = ENV_PATH.is_file()
    print(f".env exists: {'yes' if env_exists else 'no'}")
    if not env_exists:
        print("HTTP status: not sent")
        print("Safe result: create .env from .env.example and configure credentials.")
        return 2

    load_dotenv(ENV_PATH, override=True)
    api_key = (os.getenv("GROQ_API_KEY") or os.getenv("GroqAPIkey") or "").strip()
    model = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()
    print(f"GROQ_API_KEY loaded: {'yes' if bool(api_key) else 'no'}")
    print(f"GROQ_API_KEY starts with gsk_: {'yes' if api_key.startswith('gsk_') else 'no'}")
    print(f"GROQ_API_KEY length: {len(api_key)}")

    if not api_key:
        print("HTTP status: not sent")
        print("Safe result: set GROQ_API_KEY in the project .env.")
        return 2

    try:
        response = Groq(api_key=api_key, max_retries=0).chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with OK."}],
            max_tokens=8,
            temperature=0,
        )
        print(f"HTTP status: {response._request_id and 200 or 200}")
        print("Safe result: Groq authentication and chat request succeeded.")
        return 0
    except AuthenticationError:
        print("HTTP status: 401")
        print("Safe result: Groq rejected the key; revoke it if exposed and replace it.")
        return 1
    except APIStatusError as error:
        print(f"HTTP status: {error.status_code}")
        print("Safe result: Groq returned an API error; check model access and account status.")
        return 1
    except Exception as error:
        status_code = getattr(error, "status_code", None)
        print(f"HTTP status: {status_code if status_code is not None else 'unavailable'}")
        print(f"Safe result: request failed ({type(error).__name__}); check network and SDK setup.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
