import streamlit as st
from google import genai
from vision_engine import extract_books_from_image
from data_fetcher import get_book_details
from recommender import rank_books
import auth
from models import init_db, get_cached_book, save_to_cache

import os
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    client = genai.Client(api_key=api_key)

st.set_page_config(
    page_title="AI Bookshelf Analyzer",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stButton>button { width: 100%; border-radius: 8px; background-color: #4CAF50; color: white; font-weight: 600; padding: 0.5rem 1rem; transition: all 0.3s ease; }
    .stButton>button:hover { background-color: #45a049; }
    .main-title { font-size: 2.8rem; font-weight: 700; margin-bottom: 0.2rem; }
    .sub-title { font-size: 1.1rem; color: #666; margin-bottom: 2rem; }
    .top-book-card { background-color: #f8f9fa; padding: 1.5rem; border-radius: 10px; border-left: 5px solid #4CAF50; margin-bottom: 1rem; color: #333; }
    .explanation-box { background-color: #e8f4f8; padding: 1rem; border-radius: 8px; margin-top: 1rem; font-style: italic; color: #02506b; }
</style>
""", unsafe_allow_html=True)

def generate_explanation(book: dict, user_genres: list, user_history: str) -> str:
    """Uses Gemini to generate an Elevator Pitch for why this book is a good match."""
    # We construct a summary of their interests based on genres and history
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
        return "This book is a strong semantic match for your reading profile!"

def login_signup_page():
    st.markdown('<div class="main-title">📚 Bookshelf Analyzer Login</div>', unsafe_allow_html=True)
    st.write("Please log in or sign up to save your preferences and liked books.")
    
    tab1, tab2 = st.tabs(["Login", "Sign Up"])
    
    with tab1:
        with st.form("login_form"):
            l_user = st.text_input("Username")
            l_pass = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")
            if submitted:
                success, result = auth.authenticate_user(l_user, l_pass)
                if success:
                    st.session_state.user_id = result
                    st.session_state.username = l_user
                    st.success("Logged in successfully!")
                    st.rerun()
                else:
                    st.error(result)

    with tab2:
        with st.form("signup_form"):
            s_user = st.text_input("Choose a Username")
            s_pass = st.text_input("Choose a Password", type="password")
            s_submitted = st.form_submit_button("Sign Up")
            if s_submitted:
                if len(s_user) < 3 or len(s_pass) < 3:
                    st.error("Username and password must be at least 3 characters.")
                else:
                    success, msg = auth.create_user(s_user, s_pass)
                    if success:
                        st.success("Account created! You can now log in.")
                    else:
                        st.error(msg)

def main_app():
    user_id = st.session_state.user_id
    profile = auth.get_user_profile(user_id)
    liked_books_list = auth.get_liked_books(user_id)
    
    # --- Sidebar Configuration ---
    with st.sidebar:
        st.header(f"👤 {st.session_state.username}")
        if st.button("Logout"):
            del st.session_state.user_id
            del st.session_state.username
            st.rerun()
            
        st.write("---")
        st.header("⚙️ Reader Profile")
        
        genres = ["Sci-Fi", "Fantasy", "Thriller", "Non-Fiction", "Romance", "Mystery", "Biography", "Historical Fiction"]
        default_genres = profile["genres"] if profile and profile["genres"] else []
        # Filter defaults to ensure they exist in options
        default_genres = [g for g in default_genres if g in genres]
        
        selected_genres = st.multiselect("Favorite Genres", options=genres, default=default_genres)
        
        if selected_genres != default_genres:
            auth.update_user_genres(user_id, selected_genres)
            st.success("Genres updated!")
        
        recent_books = st.text_area("Recent Favorite Books", placeholder="e.g., The Martian, Dune...")
        
        if liked_books_list:
            liked_str = ", ".join(liked_books_list)
            st.caption(f"📚 **Saved to Profile:** {liked_str}")
            recent_books = f"{recent_books}\n\nPreviously Liked in App: {liked_str}".strip()

    # --- Main Area ---
    st.markdown('<div class="main-title">📚 Bookshelf Analyzer</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Upload a photo of your bookshelf, and we\'ll extract the titles and recommend your next read!</div>', unsafe_allow_html=True)

    uploaded_file = st.file_uploader("Upload an image of your bookshelf", type=["png", "jpg", "jpeg"])
    
    hint = ""
    if 'show_hint' in st.session_state and st.session_state.show_hint:
        st.warning("We had trouble identifying books in the last image.")
        hint = st.text_input("Optional Hint (e.g., 'They are Harry Potter books' or 'Author is Brandon Sanderson'):")
        
    st.write("---")
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        analyze_button = st.button("🔍 Analyze Bookshelf", use_container_width=True)

    # --- Logic ---
    if analyze_button:
        if uploaded_file is None:
            st.warning("Please upload a photo of your bookshelf before analyzing!")
        else:
            try:
                image_bytes = uploaded_file.getvalue()

                # Phase 1: Gemini Vision
                with st.spinner("Reading book spines (Gemini Vision)..."):
                    extracted_books = extract_books_from_image(image_bytes, hint=hint)
                
                if not extracted_books:
                    st.session_state.show_hint = True
                    st.error("Could not find any books. Check image clarity or provide a hint, then try again.")
                    st.rerun()
                    
                st.session_state.show_hint = False

                # Check cache for each extracted book
                cached_books = []
                uncached_books = []

                for book in extracted_books:
                    title = book.get("title", "")
                    cached_data = None
                    if title:
                        cached_data = get_cached_book(title)
                    
                    if cached_data:
                        # Reconstruct book details from cache, keeping current OCR confidence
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

                # Fetch and embed uncached books (if any)
                enriched_new_books = []
                if uncached_books:
                    # Phase 2: Metadata Expansion for new books
                    with st.spinner("Fetching metadata for new books (Google Books)..."):
                        enriched_new_books = get_book_details(uncached_books)

                # Combine cached and newly fetched metadata
                all_books = cached_books + enriched_new_books

                # Phase 3: Semantic Search & Ranking (also batches embedding calls for new books)
                with st.spinner("Ranking books with Gemini Embeddings..."):
                    ranked_books = rank_books(all_books, selected_genres, recent_books)

                if not ranked_books:
                    st.warning("No valid books could be processed.")
                    return

                # Cache newly fetched books to database
                if enriched_new_books:
                    with st.spinner("Caching new books to database..."):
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

                # --- Display Results ---
                st.success("Analysis Complete!")
                
                # Display Top Book
                top_book = ranked_books[0]
                st.markdown("### 🏆 Top Recommendation")
                
                # Phase 5: Explainable Recommendations
                with st.spinner("Writing custom Elevator Pitch..."):
                    explanation = generate_explanation(top_book, selected_genres, recent_books)
                
                top_title = top_book.get('title', 'Unknown Title')
                top_author = top_book.get('author', 'Unknown Author')
                top_desc = top_book.get('description', 'No description available.')
                top_score = top_book.get('similarity_score', 0.0)
                top_conf = top_book.get('confidence', 0.0)
                top_rating = top_book.get('rating', 'N/A')
                top_year = top_book.get('publish_year', 'N/A')
                
                st.markdown(f"""
                <div class="top-book-card">
                    <h3 style="margin-top:0;">{top_title} <span style='font-size: 1.2rem; font-weight:normal; color:#555;'>by {top_author}</span></h3>
                    <p>
                        <strong>Match Score:</strong> {top_score:.3f} &nbsp;|&nbsp; 
                        <strong>Vision Confidence:</strong> {top_conf:.2f} &nbsp;|&nbsp; 
                        <strong>Rating:</strong> ⭐ {top_rating} &nbsp;|&nbsp; 
                        <strong>Published:</strong> {top_year}
                    </p>
                    <p style="line-height: 1.5;">{top_desc}</p>
                    <div class="explanation-box">✨ <strong>AI Reasoning:</strong> {explanation}</div>
                </div>
                """, unsafe_allow_html=True)
                
                # Phase 4: Feedback Learning Loop for Top Book
                colA, colB, _ = st.columns([1, 1, 4])
                with colA:
                    if st.button("👍 Like", key="like_top"):
                        if top_title not in liked_books_list:
                            auth.add_liked_book(user_id, top_title)
                            st.success("Saved!")
                            st.rerun()
                with colB:
                    if st.button("👎 Dislike", key="dislike_top"):
                        st.info("We'll avoid similar books next time.")

                # Display Remaining Books
                if len(ranked_books) > 1:
                    st.markdown("### 📚 Other Books on this Shelf")
                    for i, book in enumerate(ranked_books[1:]):
                        b_title = book.get('title', 'Unknown Title')
                        b_author = book.get('author', 'Unknown Author')
                        b_score = book.get('similarity_score', 0.0)
                        b_conf = book.get('confidence', 0.0)
                        
                        with st.expander(f"{b_title} by {b_author} (Match: {b_score:.3f} | Conf: {b_conf:.2f})"):
                            st.write(book.get('description', 'No description available.'))
                            if book.get('categories'):
                                st.caption(f"Categories: {', '.join(book.get('categories'))}")
                            
                            if st.button("👍 Like", key=f"like_{i}"):
                                if b_title not in liked_books_list:
                                    auth.add_liked_book(user_id, b_title)
                                    st.success("Saved!")
                                    st.rerun()

            except Exception as e:
                st.error(f"An unexpected error occurred: {e}")

def main():
    try:
        init_db()
    except Exception as e:
        st.error(f"Database Initialization Error: {e}. Ensure PostgreSQL is running and DATABASE_URL is correct.")
        return

    if 'user_id' not in st.session_state:
        login_signup_page()
    else:
        main_app()

if __name__ == "__main__":
    main()
