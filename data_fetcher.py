import requests
from concurrent.futures import ThreadPoolExecutor

def fetch_single_book_metadata(book: dict) -> dict:
    """Queries the Google Books API for a single book and appends description, categories, rating, year."""
    title = book.get("title", "")
    author = book.get("author", "")
    
    # Initialize default fallback values
    book["description"] = "No description available."
    book["categories"] = []
    book["rating"] = "N/A"
    book["publish_year"] = "N/A"
    
    if not title:
        return book
        
    # Construct the query strings
    query_parts = []
    if title:
        query_parts.append(f"intitle:{title}")
    if author:
        query_parts.append(f"inauthor:{author}")
        
    google_query = " ".join(query_parts)
    
    try:
        url = "https://www.googleapis.com/books/v1/volumes"
        response = requests.get(url, params={"q": google_query}, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "items" in data and len(data["items"]) > 0:
                top_result = data["items"][0]
                volume_info = top_result.get("volumeInfo", {})
                
                book["description"] = volume_info.get("description", "No description available.")
                book["categories"] = volume_info.get("categories", [])
                
                # Try to get rating and year from Google API
                rating_avg = volume_info.get("averageRating")
                book["rating"] = round(rating_avg, 1) if rating_avg is not None else "N/A"
                pub_date = volume_info.get("publishedDate", "")
                book["publish_year"] = pub_date[:4] if len(pub_date) >= 4 else "N/A"
                
        else:
            print(f"Warning: Google API Error for '{title}' - Status Code {response.status_code}")
            
    except requests.exceptions.RequestException as e:
        print(f"Error: Network error fetching Google Books details for '{title}': {e}")
        
    return book

def get_book_details(book_list: list) -> list:
    """
    Takes a list of book dictionaries containing 'title' and 'author'.
    Queries the Google Books API concurrently and appends descriptions and categories.
    """
    if not book_list:
        return []
        
    max_workers = min(10, len(book_list))
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        enhanced_books = list(executor.map(fetch_single_book_metadata, book_list))
        
    return enhanced_books

