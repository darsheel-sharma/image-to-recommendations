import os
from google import genai
from google.genai import types

def main():
    api_key = os.getenv("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)
    
    print("Testing generate_content...")
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents='Tell me a short joke.'
    )
    print("Joke:", response.text)
    
    print("Testing embed_content...")
    emb_response = client.models.embed_content(
        model='text-embedding-004',
        contents='Hello world'
    )
    print("Embedding length:", len(emb_response.embeddings[0].values))

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    main()
