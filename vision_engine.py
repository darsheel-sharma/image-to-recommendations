import os
import json
import streamlit as st
from google import genai
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    client = genai.Client(api_key=api_key)

@st.cache_data(show_spinner=False)
def extract_books_from_image(image_bytes: bytes, hint: str = "") -> list:
    """
    Uses Gemini 1.5 Flash Vision to identify books in an image.
    Optionally accepts a 'hint' string to help guide extraction if the image is blurry.
    """
    if not api_key:
        print("Warning: GEMINI_API_KEY not found in environment variables.")
        return []


    
    hint_text = f"\nThe user has provided a hint to help you identify the books: '{hint}'" if hint else ""

    prompt = f"""
    You are an intelligent vision assistant and librarian. 
    Look at the attached image of a bookshelf or stack of books. Identify all the book titles and authors you can see.{hint_text}
    
    Extract them cleanly. For each book, assign a 'confidence' score (a float between 0.0 and 1.0) 
    indicating how certain you are about the extraction.
    
    Do not include any markdown formatting, backticks, or conversational text. Output the raw JSON array.
    Format MUST be exactly like this:
    [
      {{"title": "Book 1", "author": "Author A", "confidence": 0.95}}
    ]
    """
    
    try:
        try:
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=[
                    prompt,
                    genai.types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
                ]
            )
        except Exception as e:
            print(f"gemini-2.5-flash failed: {e}. Trying fallback to gemini-flash-latest...")
            response = client.models.generate_content(
                model='gemini-flash-latest',
                contents=[
                    prompt,
                    genai.types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
                ]
            )
        output_text = response.text.strip()
        
        # Fallback markdown stripping
        if output_text.startswith("```json"):
            output_text = output_text[7:]
        if output_text.startswith("```"):
            output_text = output_text[3:]
        if output_text.endswith("```"):
            output_text = output_text[:-3]
        output_text = output_text.strip()

        books = json.loads(output_text)
        
        if not isinstance(books, list):
            print("Error: Parsed JSON is not a list.")
            return []
            
        return books

    except json.JSONDecodeError as e:
        print(f"JSON Decoding Error: {e}")
        return []
    except Exception as e:
        print(f"Vision Engine Error: {e}")
        return []
