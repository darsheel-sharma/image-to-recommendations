import os
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from dotenv import load_dotenv

import auth
from models import init_db, get_cached_book, save_to_cache
from vision_engine import extract_books_from_image
from data_fetcher import get_book_details
from recommender import rank_books

load_dotenv()

# Initialize DB on startup
try:
    init_db()
except Exception as e:
    print(f"Database Init Error: {e}")

app = FastAPI(title="AI Bookshelf Analyzer API")

# Enable CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    client = genai.Client(api_key=api_key)
else:
    client = None

# Pydantic Schemas
class SignupRequest(BaseModel):
    username: str
    password: str

class LoginRequest(BaseModel):
    username: str
    password: str

class GenresRequest(BaseModel):
    user_id: int
    genres: list[str]

class LikeRequest(BaseModel):
    user_id: int
    title: str

def generate_explanation(book: dict, user_genres: list, user_history: str) -> str:
    """Uses Gemini to generate an Elevator Pitch for why this book is a good match."""
    if not client:
        return "This book is a strong semantic match for your reading profile!"
        
    interests = f"{', '.join(user_genres)} and {user_history}".strip(' and ')
    if not interests:
        interests = "a variety of topics"
        
    prompt = f"""
    The user loves books about [{interests}]. I am recommending the book [{book.get('title')}]. 
    In exactly two sentences, tell the user why they will love this book based on their specific interests.
    """
    try:
        try:
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt
            )
        except Exception as e:
            print(f"Explanation gemini-2.5-flash failed: {e}. Falling back to gemini-flash-latest...")
            response = client.models.generate_content(
                model='gemini-flash-latest',
                contents=prompt
            )
        return response.text.strip()
    except Exception as e:
        print(f"Explanation error: {e}")
        return "This book is a strong semantic match for your reading profile!"

# Routes
@app.post("/api/auth/signup")
def signup(payload: SignupRequest):
    if len(payload.username) < 3 or len(payload.password) < 3:
        raise HTTPException(status_code=400, detail="Username and password must be at least 3 characters.")
    success, msg = auth.create_user(payload.username, payload.password)
    if not success:
        raise HTTPException(status_code=400, detail=msg)
    return {"success": True, "message": msg}

@app.post("/api/auth/login")
def login(payload: LoginRequest):
    success, result = auth.authenticate_user(payload.username, payload.password)
    if not success:
        raise HTTPException(status_code=401, detail=result)
    return {"success": True, "user_id": result, "username": payload.username}

@app.get("/api/profile")
def get_profile(user_id: int):
    profile = auth.get_user_profile(user_id)
    if not profile:
        raise HTTPException(status_code=404, detail="User not found")
    liked_books = auth.get_liked_books(user_id)
    return {
        "username": profile["username"],
        "genres": profile["genres"],
        "liked_books": liked_books
    }

@app.post("/api/profile/genres")
def update_genres(payload: GenresRequest):
    success = auth.update_user_genres(payload.user_id, payload.genres)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update genres")
    return {"success": True}

@app.post("/api/profile/like")
def add_like(payload: LikeRequest):
    success = auth.add_liked_book(payload.user_id, payload.title)
    return {"success": success}

@app.post("/api/analyze")
async def analyze_bookshelf(
    file: UploadFile = File(...),
    hint: str = Form(""),
    user_id: int = Form(...)
):
    try:
        image_bytes = await file.read()
        
        # 1. Vision Extraction
        extracted_books = extract_books_from_image(image_bytes, hint=hint)
        if not extracted_books:
            return {"success": False, "error": "No books found. Check image clarity or provide a hint."}
            
        # 2. Check Cache
        cached_books = []
        uncached_books = []
        for book in extracted_books:
            title = book.get("title", "")
            cached_data = None
            if title:
                cached_data = get_cached_book(title)
            
            if cached_data:
                book.update({
                    "description": cached_data["description"],
                    "categories": cached_data["categories"],
                    "rating": cached_data["rating"],
                    "publish_year": cached_data["publish_year"],
                    "embedding": cached_data["embedding"]
                })
                cached_books.append(book)
            else:
                uncached_books.append(book)
                
        # 3. Fetch Uncached Details Concurrently
        enriched_new_books = []
        if uncached_books:
            enriched_new_books = get_book_details(uncached_books)
            
        all_books = cached_books + enriched_new_books
        
        # 4. Fetch User Profile Preferences for Ranking
        profile = auth.get_user_profile(user_id)
        liked_list = auth.get_liked_books(user_id)
        user_genres = profile["genres"] if profile and profile["genres"] else []
        liked_str = ", ".join(liked_list) if liked_list else ""
        
        # 5. Semantic Ranking
        ranked_books = rank_books(all_books, user_genres, liked_str)
        if not ranked_books:
            return {"success": False, "error": "No valid books could be ranked."}
            
        # 6. Cache new books to DB in the background
        if enriched_new_books:
            for book in enriched_new_books:
                save_to_cache(
                    title=book.get("title", ""),
                    author=book.get("author", ""),
                    description=book.get("description", ""),
                    categories=book.get("categories", []),
                    rating=book.get("rating", "N/A"),
                    publish_year=book.get("publish_year", "N/A"),
                    embedding=book.get("embedding", [])
                )
                
        # 7. Generate Elevator Pitch for Top Book
        top_book = ranked_books[0]
        explanation = generate_explanation(top_book, user_genres, liked_str)
        
        # Strip embeddings before sending response to make response lightweight
        for book in ranked_books:
            if "embedding" in book:
                del book["embedding"]
                
        return {
            "success": True,
            "ranked_books": ranked_books,
            "top_book": top_book,
            "explanation": explanation
        }
        
    except Exception as e:
        print(f"Analyze error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
