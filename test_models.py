import os
from google import genai

def main():
    api_key = os.getenv("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)
    
    print("Listing models...")
    for m in client.models.list():
        if 'embed' in m.name.lower():
            print(f"Name: {m.name}, Display: {m.display_name}")

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    main()
