import os
import numpy as np
from sqlalchemy import create_engine, Column, Integer, String, Text, LargeBinary
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.schema import ForeignKey
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/bookshelf")

engine = create_engine(DATABASE_URL)
Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    favorite_genres = Column(Text, default="")
    
class LikedBook(Base):
    __tablename__ = 'liked_books'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    title = Column(String(255), nullable=False)

class CachedBook(Base):
    __tablename__ = 'cached_books'
    id = Column(Integer, primary_key=True)
    title = Column(String(255), unique=True, nullable=False, index=True)
    author = Column(String(255))
    description = Column(Text)
    categories = Column(Text)  # Comma-separated list
    rating = Column(String(50))
    publish_year = Column(String(50))
    embedding = Column(LargeBinary) # Float32 numpy array bytes (12,288 bytes)

def init_db():
    Base.metadata.create_all(engine)

SessionLocal = sessionmaker(bind=engine)

def get_cached_book(title: str):
    session = SessionLocal()
    try:
        cached = session.query(CachedBook).filter(CachedBook.title.ilike(title.strip())).first()
        if cached:
            emb_vector = []
            if cached.embedding:
                emb_vector = np.frombuffer(cached.embedding, dtype=np.float32).tolist()
            return {
                "title": cached.title,
                "author": cached.author,
                "description": cached.description,
                "categories": cached.categories.split(",") if cached.categories else [],
                "rating": cached.rating,
                "publish_year": cached.publish_year,
                "embedding": emb_vector
            }
        return None
    except Exception as e:
        print(f"Error reading from cache: {e}")
        return None
    finally:
        session.close()

def save_to_cache(title: str, author: str, description: str, categories: list, rating: str, publish_year: str, embedding: list):
    session = SessionLocal()
    try:
        # Check if already exists to prevent duplicate insertion error
        existing = session.query(CachedBook).filter(CachedBook.title.ilike(title.strip())).first()
        if existing:
            return
            
        categories_str = ",".join(categories) if isinstance(categories, list) else str(categories)
        
        embedding_bytes = None
        if embedding:
            embedding_bytes = np.array(embedding, dtype=np.float32).tobytes()
            
        new_book = CachedBook(
            title=title.strip(),
            author=author,
            description=description,
            categories=categories_str,
            rating=rating,
            publish_year=publish_year,
            embedding=embedding_bytes
        )
        session.add(new_book)
        session.commit()
    except Exception as e:
        session.rollback()
        print(f"Error saving book to cache: {e}")
    finally:
        session.close()

