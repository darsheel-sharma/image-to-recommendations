# 📚 AI Bookshelf Analyzer

The **AI Bookshelf Analyzer** is a decoupled full-stack application that solves the "what should I read next" dilemma. By uploading an image of a physical bookshelf, the application automatically extracts book spines, enriches them with global metadata via the Google Books API, and computes semantic similarity comparisons against a personalized user reading profile to rank recommendations.

The project features a PostgreSQL database for session management, user credentials hashing (`bcrypt`), and high-performance NumPy-serialized binary caching for book metadata and embedding vectors.

---

## 🚀 Key Features

*   **Decoupled Full-Stack Architecture:** Combines an asynchronous Python FastAPI backend with a fast React Single Page Application (SPA) built via Vite.
*   **Intelligent Spine OCR:** Identifies titles and authors from bookshelves using `gemini-2.5-flash`'s multimodal vision capabilities, returning structured JSON results.
*   **Automatic Availability Fallbacks:** Features an automated try-except fallback mechanism that redirects analysis queries to the highly stable production model `gemini-flash-latest` (Gemini 1.5 Flash) if the primary model is busy or unavailable (503 Service Unavailable).
*   **Parallel Metadata Enrichment:** Fetches book summaries, genres, average ratings, and publication years concurrently from the Google Books API using a multi-threaded `ThreadPoolExecutor`.
*   **Vector Caching Layer:** Caches book details and embeddings in PostgreSQL to reduce network latency. Subsequent scans of previously processed books are **near-instantaneous** (0 network delay).
*   **Binary Embedding Storage:** Compresses `gemini-embedding-2`'s 3072-dimensional vector arrays using NumPy binary conversions (`tobytes()`), shrinking database row sizes from **~40 KB** (string format) down to exactly **12 KB** per book.
*   **Semantic Matching & Ranking:** Combines user's favorite genres, recent reading history, and liked books into a User Profile Document. Generates a profile embedding vector and computes in-memory Cosine Similarity against shelf books using `scikit-learn`.
*   **Explainable AI Pitch:** Provides a custom two-sentence Elevator Pitch explaining *why* the recommended book matches the user's reading interests.
*   **Feedback Loops:** Interactive 👍 Like (saves to profile/database) and 👎 Dislike buttons to refine recommendations in real-time.

---

## 🏗️ Technical Architecture & Directory Structure

```
recommend/
│
├── frontend/                  # Vite + React Client
│   ├── src/
│   │   ├── App.jsx            # Core UI Component (Auth screens, sidebar, main panels)
│   │   ├── App.css            # Dark mode glassmorphism themes & custom animations
│   │   ├── index.css          # Clean page resets and Google font imports
│   │   └── main.jsx           # ReactDOM React application bootstrap
│   ├── vite.config.js         # Port proxy configuration (routes /api to port 8000)
│   └── package.json           # React dependencies
│
├── server.py                  # FastAPI REST API Server (Uvicorn)
├── models.py                  # PostgreSQL tables definitions & SQLAlchemy models
├── auth.py                    # Password hashing (bcrypt) & authentication logic
├── vision_engine.py           # Spine OCR pipeline (Gemini Client connection)
├── data_fetcher.py            # Concurrent Google Books API metadata fetcher
├── recommender.py             # Semantic batched vector embedding & similarity computation
├── HOW_TO_RUN.md              # Startup & Setup guide
├── requirements.txt           # Python dependency manifest
└── errors_and_changes.md      # Troubleshooting & Bugfix registry
```

---

## 💾 Database Schemas & Persistence

Database interactions are managed via **SQLAlchemy** connected to PostgreSQL. The schema consists of three core tables:

### 1. `users` Table
Stores user credentials and profile state.
*   `id` (Integer, Primary Key)
*   `username` (String(50), Unique, Not Null)
*   `password_hash` (String(255), Not Null) - encrypted using `bcrypt` blowfish salt.
*   `favorite_genres` (Text) - comma-separated list of selected genres.

### 2. `liked_books` Table
Stores individual user liked books to refine recommendation engines.
*   `id` (Integer, Primary Key)
*   `user_id` (Integer, Foreign Key linking to `users.id`)
*   `title` (String(255), Not Null)

### 3. `cached_books` Table
Caches enriched books and embeddings to bypass external APIs on repeats.
*   `id` (Integer, Primary Key)
*   `title` (String(255), Unique, Not Null, Indexed for fast queries)
*   `author` (String(255))
*   `description` (Text)
*   `categories` (Text) - comma-separated categories list.
*   `rating` (String(50)) - average score from Google Books.
*   `publish_year` (String(50))
*   `embedding` (LargeBinary) - **12,288-byte buffer** storing the 3072-dimensional vector. Serialization uses NumPy:
    *   *Serialization:* `np.array(embedding, dtype=np.float32).tobytes()`
    *   *Deserialization:* `np.frombuffer(binary_data, dtype=np.float32).tolist()`

---

## 🔌 API Endpoints Specifications

FastAPI exposes JSON endpoints to the React client:

| HTTP Method | Route | Description | Payload Schema |
| :--- | :--- | :--- | :--- |
| **POST** | `/api/auth/signup` | Registers a new user account | `{ "username": "...", "password": "..." }` |
| **POST** | `/api/auth/login` | Authenticates user | `{ "username": "...", "password": "..." }` |
| **GET** | `/api/profile` | Retrieves genres & liked books lists | Query Param: `user_id` |
| **POST** | `/api/profile/genres` | Updates favorite genres | `{ "user_id": ..., "genres": [...] }` |
| **POST** | `/api/profile/like` | Saves a book to favorites | `{ "user_id": ..., "title": "..." }` |
| **POST** | `/api/analyze` | Processes image, runs OCR, queries cache/APIs, and ranks books | Multi-part Form: `file` (image), `hint` (text), `user_id` |

---

## 🛠️ The Technology Stack

*   **Frontend UI:** React (JavaScript SPA via Vite)
*   **Styling System:** Vanilla CSS (Outfit font, custom animations, glassmorphism filters)
*   **Web Framework:** FastAPI + Uvicorn server
*   **ORM Layer:** SQLAlchemy
*   **Database:** PostgreSQL + psycopg2-binary
*   **Cryptography:** bcrypt
*   **Vector Engine:** scikit-learn (in-memory Cosine Similarity) + NumPy arrays
*   **AI Models:**
    *   **Vision Spine OCR:** `gemini-2.5-flash` (with fallback to `gemini-flash-latest`)
    *   **Semantic Embeddings:** `gemini-embedding-2` (3072-dimensional vectors)
    *   **Elevator Pitch Generation:** `gemini-2.5-flash` (with fallback to `gemini-flash-latest`)

---

## 🏁 Quick Start

Please check [HOW_TO_RUN.md](file:///d:/Work/InternPrep/AIML/recommend/HOW_TO_RUN.md) for full instructions on configuring database environment variables, running the virtual environment (`venv`), launching the backend server, and building the React client.
