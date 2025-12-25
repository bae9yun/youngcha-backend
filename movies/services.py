import requests
import os

# API key is now managed via environment variables in .env file.
GMS_API_KEY = os.getenv("GMS_API_KEY")
GMS_API_URL = "https://gms.ssafy.io/gmsapi/api.openai.com/v1/chat/completions"

def detect_spoiler(text: str) -> bool:
    """
    Calls the GMS API to detect if the given text contains a spoiler.
    """
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GMS_API_KEY}",
    }
    
    data = {
        "model": "gpt-5-nano",
        "messages": [
            {
                "role": "developer",
                "content": "이 텍스트가 줄거리/결말/반전 스포일러를 포함하는지, 'YES' 또는 'NO'로만 답해라",
            },
            {
                "role": "user",
                "content": text,
            }
        ],
    }
    
    try:
        response = requests.post(GMS_API_URL, headers=headers, json=data)
        response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)
        
        result = response.json()
        model_response = result.get("choices", [{}])[0].get("message", {}).get("content", "").strip().upper()

        return model_response == "YES"

    except requests.exceptions.RequestException as e:
        print(f"An error occurred while calling the GMS API: {e}")
        # In case of API error, default to not being a spoiler
        return False
    except (IndexError, KeyError) as e:
        print(f"An error occurred while parsing the API response: {e}")
        # In case of parsing error, default to not being a spoiler
        return False

