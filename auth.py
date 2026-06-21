import bcrypt
from models import SessionLocal, User, LikedBook

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

def create_user(username, password):
    session = SessionLocal()
    try:
        if session.query(User).filter_by(username=username).first():
            return False, "Username already exists."
        
        new_user = User(username=username, password_hash=hash_password(password))
        session.add(new_user)
        session.commit()
        return True, "User created successfully."
    except Exception as e:
        session.rollback()
        return False, str(e)
    finally:
        session.close()

def authenticate_user(username, password):
    session = SessionLocal()
    try:
        user = session.query(User).filter_by(username=username).first()
        if user and verify_password(password, user.password_hash):
            return True, user.id
        return False, "Invalid username or password."
    finally:
        session.close()

def get_user_profile(user_id):
    session = SessionLocal()
    try:
        user = session.query(User).filter_by(id=user_id).first()
        if user:
            return {
                "username": user.username,
                "genres": user.favorite_genres.split(',') if user.favorite_genres else []
            }
        return None
    finally:
        session.close()

def update_user_genres(user_id, genres):
    session = SessionLocal()
    try:
        user = session.query(User).filter_by(id=user_id).first()
        if user:
            user.favorite_genres = ",".join(genres)
            session.commit()
            return True
    finally:
        session.close()

def get_liked_books(user_id):
    session = SessionLocal()
    try:
        books = session.query(LikedBook).filter_by(user_id=user_id).all()
        return [b.title for b in books]
    finally:
        session.close()

def add_liked_book(user_id, title):
    session = SessionLocal()
    try:
        # Check if already liked
        if not session.query(LikedBook).filter_by(user_id=user_id, title=title).first():
            new_book = LikedBook(user_id=user_id, title=title)
            session.add(new_book)
            session.commit()
            return True
        return False
    except Exception as e:
        session.rollback()
        return False
    finally:
        session.close()
