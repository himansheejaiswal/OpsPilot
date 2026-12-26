
import json
import os
import urllib.request
import urllib.error


OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://host.docker.internal:11434/api/generate"
)

MODEL_NAME = "qwen2.5:1.5b"


def generate_response(prompt: str) -> str:
    """
    Generate an AI response using the locally running Ollama model.
    No paid external AI API is used.
    """

    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1
        }
    }

    request_data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        OLLAMA_URL,
        data=request_data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))

        return result.get("response", "").strip()

    except urllib.error.URLError as error:
        return f"ERROR: Cannot connect to local Ollama: {error}"

    except TimeoutError:
        return "ERROR: Ollama request timed out."

    except (ValueError, KeyError) as error:
        return f"ERROR: Invalid Ollama response: {error}"
