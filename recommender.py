import os
from google import genai
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    client = genai.Client(api_key=api_key)
else:
    client = None

def get_embedding(text_content: str) -> list:
    """Uses Gemini API to generate an embedding for the given text."""
    if not text_content or not text_content.strip() or not client:
        return [0.0] * 3072
    
    try:
        result = client.models.embed_content(
            model="gemini-embedding-2",
            contents=text_content,
        )
        return result.embeddings[0].values
    except Exception as e:
        print(f"Embedding error: {e}")
        return [0.0] * 3072

def get_embeddings_batch(texts: list) -> list:
    """Uses Gemini API to generate embeddings for a list of texts in a single batch request."""
    if not texts or not client:
        return [[0.0] * 3072] * len(texts)
        
    from google.genai import types
    try:
        contents = [types.Content(parts=[types.Part.from_text(text=t)]) for t in texts]
        result = client.models.embed_content(
            model="gemini-embedding-2",
            contents=contents,
        )
        return [emb.values for emb in result.embeddings]
    except Exception as e:
        print(f"Batch embedding error: {e}")
        return [[0.0] * 3072] * len(texts)

def rank_books(enriched_book_list: list, user_genres: list, user_history: str) -> list:
    """
    Ranks books using Gemini Embeddings and in-memory cosine similarity via scikit-learn.
    """
    if not enriched_book_list:
        return []

    # 1. Embed the User Profile
    genres_str = " ".join(user_genres) if user_genres else ""
    user_profile_doc = f"{genres_str} {user_history}".strip()
    
    if not user_profile_doc:
        for book in enriched_book_list:
            book["similarity_score"] = 0.0
        return enriched_book_list

    user_embedding = get_embedding(user_profile_doc)
    user_vec = np.array(user_embedding).reshape(1, -1)
    
    try:
        # 2. Embed each book (only if not already embedded)
        book_docs_to_embed = []
        book_indices_to_embed = []
        
        for idx, book in enumerate(enriched_book_list):
            if "embedding" in book and book["embedding"]:
                continue
            
            title = book.get("title", "")
            author = book.get("author", "")
            categories = book.get("categories", [])
            categories_str = " ".join(categories) if isinstance(categories, list) else str(categories)
            description = book.get("description", "")
            
            book_doc = f"Title: {title}. Author: {author}. Genres: {categories_str}. Plot: {description}"
            book_docs_to_embed.append(book_doc)
            book_indices_to_embed.append(idx)
            
        # Call batch embedding for uncached books
        if book_docs_to_embed:
            new_embeddings = get_embeddings_batch(book_docs_to_embed)
            for sub_idx, idx in enumerate(book_indices_to_embed):
                enriched_book_list[idx]["embedding"] = new_embeddings[sub_idx]
                
        # Extract all book vectors (ensure fallbacks if somehow missing)
        book_vectors = []
        for book in enriched_book_list:
            vector = book.get("embedding")
            if not vector:
                vector = [0.0] * 3072
            book_vectors.append(vector)
            
        # 3. Perform in-memory similarity search
        if book_vectors:
            book_matrix = np.array(book_vectors)
            similarities = cosine_similarity(user_vec, book_matrix)[0]
            
            for i, book in enumerate(enriched_book_list):
                book["similarity_score"] = float(similarities[i])
                
        # 4. Sort results
        ranked_list = sorted(enriched_book_list, key=lambda x: x.get("similarity_score", 0.0), reverse=True)
        return ranked_list
        
    except Exception as e:
        print(f"Embedding/Ranking Error: {e}")
        # Fallback to unranked if connection fails
        for book in enriched_book_list:
            book["similarity_score"] = 0.0
        return enriched_book_list
