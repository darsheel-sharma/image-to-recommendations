import { useState, useEffect } from 'react'
import './App.css'

const AVAILABLE_GENRES = [
  "Sci-Fi", "Fantasy", "Thriller", "Non-Fiction", 
  "Romance", "Mystery", "Biography", "Historical Fiction"
];

function App() {
  // Authentication states
  const [user, setUser] = useState(null);
  const [authTab, setAuthTab] = useState('login');
  const [usernameInput, setUsernameInput] = useState('');
  const [passwordInput, setPasswordInput] = useState('');
  
  // Dashboard & Preferences states
  const [selectedGenres, setSelectedGenres] = useState([]);
  const [recentBooks, setRecentBooks] = useState('');
  const [likedBooks, setLikedBooks] = useState([]);
  
  // Upload and Analysis states
  const [selectedFile, setSelectedFile] = useState(null);
  const [hint, setHint] = useState('');
  const [showHintField, setShowHintField] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [loadingStep, setLoadingStep] = useState('');
  
  // Results states
  const [rankedBooks, setRankedBooks] = useState([]);
  const [topBook, setTopBook] = useState(null);
  const [explanation, setExplanation] = useState('');
  const [expandedBookIndex, setExpandedBookIndex] = useState(null);

  // Status notifications
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Auto-dismiss notifications
  useEffect(() => {
    if (successMsg) {
      const timer = setTimeout(() => setSuccessMsg(''), 4000);
      return () => clearTimeout(timer);
    }
  }, [successMsg]);

  useEffect(() => {
    if (errorMsg) {
      const timer = setTimeout(() => setErrorMsg(''), 6000);
      return () => clearTimeout(timer);
    }
  }, [errorMsg]);

  // Load profile when user logs in
  useEffect(() => {
    if (user) {
      fetchProfile();
    }
  }, [user]);

  const fetchProfile = async () => {
    try {
      const res = await fetch(`/api/profile?user_id=${user.id}`);
      if (res.ok) {
        const data = await res.json();
        setSelectedGenres(data.genres || []);
        setLikedBooks(data.liked_books || []);
      }
    } catch (err) {
      console.error("Error loading user profile:", err);
    }
  };

  // Auth Handlers
  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setSuccessMsg('');
    
    if (!usernameInput.trim() || !passwordInput.trim()) {
      setErrorMsg('Username and password are required.');
      return;
    }

    const endpoint = authTab === 'login' ? '/api/auth/login' : '/api/auth/signup';
    
    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: usernameInput, password: passwordInput })
      });
      
      const data = await res.json();
      
      if (!res.ok) {
        setErrorMsg(data.detail || 'Authentication failed.');
        return;
      }
      
      if (authTab === 'login') {
        setUser({ id: data.user_id, username: data.username });
        setSuccessMsg(`Welcome back, ${data.username}!`);
      } else {
        setSuccessMsg('Account created successfully! Please log in.');
        setAuthTab('login');
      }
      
      setUsernameInput('');
      setPasswordInput('');
    } catch (err) {
      setErrorMsg('Network error. Is the server running?');
    }
  };

  const handleLogout = () => {
    setUser(null);
    setRankedBooks([]);
    setTopBook(null);
    setExplanation('');
    setSelectedGenres([]);
    setLikedBooks([]);
    setRecentBooks('');
    setSelectedFile(null);
    setHint('');
    setShowHintField(false);
  };

  // Preferences Handlers
  const handleGenreClick = async (genre) => {
    let updatedGenres;
    if (selectedGenres.includes(genre)) {
      updatedGenres = selectedGenres.filter(g => g !== genre);
    } else {
      updatedGenres = [...selectedGenres, genre];
    }
    
    setSelectedGenres(updatedGenres);
    
    // Save immediately to DB
    try {
      await fetch('/api/profile/genres', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: user.id, genres: updatedGenres })
      });
    } catch (err) {
      console.error("Failed to save genres:", err);
    }
  };

  const handleLikeBook = async (title) => {
    if (likedBooks.includes(title)) return;
    
    try {
      const res = await fetch('/api/profile/like', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: user.id, title: title })
      });
      
      const data = await res.json();
      if (data.success) {
        setLikedBooks([...likedBooks, title]);
        setSuccessMsg(`"${title}" added to your profile favorites!`);
      }
    } catch (err) {
      console.error("Error liking book:", err);
    }
  };

  // File Handling
  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
    }
  };

  // Analyze bookshelf flow
  const handleAnalyze = async () => {
    if (!selectedFile) {
      setErrorMsg("Please upload a bookshelf photo first.");
      return;
    }
    
    setAnalyzing(true);
    setErrorMsg('');
    setExplanation('');
    setRankedBooks([]);
    setTopBook(null);
    
    // Loading progress messages
    const steps = [
      "Running Vision OCR spine analysis...",
      "Matching book metadata & checking cache...",
      "Generating embeddings & computing rankings...",
      "Drafting custom elevator recommendations..."
    ];
    
    let stepIdx = 0;
    setLoadingStep(steps[0]);
    const stepInterval = setInterval(() => {
      stepIdx = (stepIdx + 1) % steps.length;
      setLoadingStep(steps[stepIdx]);
    }, 3500);

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("hint", hint);
    formData.append("user_id", user.id);

    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        body: formData
      });
      
      clearInterval(stepInterval);
      const data = await res.json();
      
      if (!res.ok) {
        throw new Error(data.detail || "Analysis failed.");
      }
      
      if (data.success) {
        setRankedBooks(data.ranked_books || []);
        setTopBook(data.top_book || null);
        setExplanation(data.explanation || '');
        setSuccessMsg("Analysis complete!");
        setShowHintField(false);
        // Refresh profile in case genres/likes changed
        fetchProfile();
      } else {
        setErrorMsg(data.error || "Could not read any books from image.");
        setShowHintField(true); // show hint block on failure
      }
    } catch (err) {
      clearInterval(stepInterval);
      setErrorMsg(err.message || "An unexpected error occurred.");
    } finally {
      setAnalyzing(false);
    }
  };

  if (!user) {
    return (
      <div className="auth-container">
        <div className="auth-card">
          <div className="auth-header">
            <h1 className="auth-logo">📚 Bookshelf AI</h1>
            <p className="auth-subtitle">AI-powered reading profile & bookshelf metadata analyzer</p>
          </div>
          
          <div className="auth-tabs">
            <button 
              className={`auth-tab-btn ${authTab === 'login' ? 'active' : ''}`}
              onClick={() => setAuthTab('login')}
            >
              Sign In
            </button>
            <button 
              className={`auth-tab-btn ${authTab === 'signup' ? 'active' : ''}`}
              onClick={() => setAuthTab('signup')}
            >
              Sign Up
            </button>
          </div>

          {errorMsg && <div className="alert alert-error">⚠️ {errorMsg}</div>}
          {successMsg && <div className="alert alert-success">✨ {successMsg}</div>}

          <form onSubmit={handleAuthSubmit}>
            <div className="form-group">
              <label>Username</label>
              <input 
                type="text" 
                className="form-input"
                placeholder="Enter username"
                value={usernameInput}
                onChange={(e) => setUsernameInput(e.target.value)}
                required
              />
            </div>
            
            <div className="form-group">
              <label>Password</label>
              <input 
                type="password" 
                className="form-input"
                placeholder="Enter password"
                value={passwordInput}
                onChange={(e) => setPasswordInput(e.target.value)}
                required
              />
            </div>
            
            <button type="submit" className="btn-primary">
              {authTab === 'login' ? 'Login' : 'Create Account'}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="dashboard-container">
      {/* Sidebar Preferences */}
      <aside className="sidebar">
        <div className="user-profile">
          <div className="avatar">
            {user.username[0].toUpperCase()}
          </div>
          <div className="user-info">
            <h4 className="username">{user.username}</h4>
            <p className="user-role">Member Profile</p>
          </div>
          <button className="btn-logout" onClick={handleLogout}>Logout</button>
        </div>

        <div className="sidebar-section">
          <h3>Favorite Genres</h3>
          <div className="genre-grid">
            {AVAILABLE_GENRES.map(genre => (
              <button
                key={genre}
                className={`genre-tag ${selectedGenres.includes(genre) ? 'selected' : ''}`}
                onClick={() => handleGenreClick(genre)}
              >
                {genre}
              </button>
            ))}
          </div>
        </div>

        <div className="sidebar-section">
          <h3>Recent Favorite Books</h3>
          <textarea
            className="recent-textarea"
            placeholder="e.g. Dune, The Martian. Helps calculate reading profiles."
            value={recentBooks}
            onChange={(e) => setRecentBooks(e.target.value)}
          />
        </div>

        {likedBooks.length > 0 && (
          <div className="sidebar-section">
            <h3>Saved Favorites</h3>
            <div className="liked-books-list">
              {likedBooks.map((bookTitle, index) => (
                <div key={index} className="liked-book-item">
                  {bookTitle}
                </div>
              ))}
            </div>
          </div>
        )}
      </aside>

      {/* Main Panel Content */}
      <main className="main-panel">
        <header className="main-header">
          <h1 className="main-title">AI Bookshelf Analyzer</h1>
          <p className="main-subtitle">Upload a photo of your bookshelf to analyze and recommend your next read!</p>
        </header>

        {errorMsg && <div className="alert alert-error">⚠️ {errorMsg}</div>}
        {successMsg && <div className="alert alert-success">✨ {successMsg}</div>}

        {/* Upload Card */}
        <div 
          className="upload-card"
          onClick={() => document.getElementById('file-upload').click()}
        >
          <input 
            type="file" 
            id="file-upload" 
            style={{ display: 'none' }}
            accept="image/*"
            onChange={handleFileChange}
          />
          <span className="upload-icon">📸</span>
          <span className="upload-label">
            {selectedFile ? 'Select another image' : 'Upload photo of bookshelf'}
          </span>
          <span className="upload-sublabel">Supports JPG, PNG or JPEG formats</span>
          {selectedFile && (
            <div>
              <span className="file-preview">📄 {selectedFile.name}</span>
            </div>
          )}
        </div>

        {/* Hint helper */}
        {showHintField && (
          <div className="hint-container">
            <div className="hint-header">
              <span>💡 Help the Vision Engine</span>
            </div>
            <p className="upload-sublabel" style={{ marginBottom: '5px' }}>
              If your bookshelf spines are blurry, input a helpful hint (e.g. "Author is Brandon Sanderson" or "Sci-Fi novels"):
            </p>
            <div className="hint-input-wrapper">
              <input 
                type="text" 
                className="form-input hint-input" 
                placeholder="Optional text hint"
                value={hint}
                onChange={(e) => setHint(e.target.value)}
              />
            </div>
          </div>
        )}

        {/* Analyze Button */}
        {!analyzing && (
          <div className="analyze-button-wrapper">
            <button 
              className="btn-primary btn-analyze" 
              onClick={handleAnalyze}
            >
              <span>🔍</span> Analyze Bookshelf
            </button>
          </div>
        )}

        {/* Loader shimmer */}
        {analyzing && (
          <div className="loader-wrapper">
            <div className="spinner"></div>
            <div className="loading-text">Analyzing bookshelf spines...</div>
            <div className="loading-subtext">{loadingStep}</div>
          </div>
        )}

        {/* Results Block */}
        {!analyzing && rankedBooks.length > 0 && (
          <div className="results-section">
            
            {/* Top recommendation showcase */}
            {topBook && (
              <div className="top-recommendation">
                <h3 className="section-title">🏆 Top Recommendation</h3>
                <div className="top-rec-card">
                  <div className="badge-winner">Winner Match</div>
                  <div className="top-rec-header">
                    <div>
                      <h2 className="book-title">{topBook.title}</h2>
                      <h4 className="book-author">by {topBook.author || 'Unknown Author'}</h4>
                    </div>
                  </div>

                  <div className="book-meta-strip">
                    <div className="meta-item">
                      <span>🎯 Match Score:</span>
                      <strong>{(topBook.similarity_score * 100).toFixed(1)}%</strong>
                    </div>
                    <div className="meta-item">
                      <span>🏷️ Genre:</span>
                      <strong>{topBook.categories?.length > 0 ? topBook.categories.join(', ') : 'N/A'}</strong>
                    </div>
                    {topBook.rating && topBook.rating !== 'N/A' && (
                      <div className="meta-item">
                        <span>⭐ Rating:</span>
                        <strong>{topBook.rating}/5</strong>
                      </div>
                    )}
                    {topBook.publish_year && topBook.publish_year !== 'N/A' && (
                      <div className="meta-item">
                        <span>📅 Published:</span>
                        <strong>{topBook.publish_year}</strong>
                      </div>
                    )}
                  </div>

                  <p className="book-description">{topBook.description}</p>

                  {explanation && (
                    <div className="ai-reasoning-box">
                      <span className="ai-reasoning-icon">✨</span>
                      <div>
                        <p className="ai-reasoning-text"><strong>AI Recommendation reasoning:</strong> {explanation}</p>
                      </div>
                    </div>
                  )}

                  <div className="feedback-actions">
                    <button 
                      className="btn-feedback btn-like"
                      onClick={() => handleLikeBook(topBook.title)}
                      disabled={likedBooks.includes(topBook.title)}
                    >
                      {likedBooks.includes(topBook.title) ? '👍 Saved to Profile' : '👍 Like & Save'}
                    </button>
                    <button 
                      className="btn-feedback btn-dislike"
                      onClick={() => setSuccessMsg("Thanks! We will refine future matches.")}
                    >
                      👎 Dislike
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* Other Books on the shelf */}
            {rankedBooks.length > 1 && (
              <div className="other-books">
                <h3 className="section-title">📚 Other Books on this Shelf</h3>
                <div className="other-books-list">
                  {rankedBooks.slice(1).map((book, index) => {
                    const isExpanded = expandedBookIndex === index;
                    return (
                      <div key={index} className={`book-card ${isExpanded ? 'expanded' : ''}`}>
                        <div 
                          className="book-card-header"
                          onClick={() => setExpandedBookIndex(isExpanded ? null : index)}
                        >
                          <div className="book-card-title-info">
                            <h4 className="book-card-title">{book.title}</h4>
                            <p className="book-card-author">by {book.author || 'Unknown'}</p>
                          </div>
                          
                          <div className="book-card-meta">
                            <span className="badge-score">
                              Match: {(book.similarity_score * 100).toFixed(0)}%
                            </span>
                            <span className="card-expand-icon">▼</span>
                          </div>
                        </div>

                        {isExpanded && (
                          <div className="book-card-content">
                            <p className="book-card-desc">{book.description}</p>
                            {book.categories?.length > 0 && (
                              <p className="upload-sublabel" style={{ marginBottom: '10px' }}>
                                <strong>Categories:</strong> {book.categories.join(', ')}
                              </p>
                            )}
                            <div className="feedback-actions">
                              <button 
                                className="btn-feedback btn-like"
                                style={{ padding: '6px 14px', fontSize: '0.8rem' }}
                                onClick={() => handleLikeBook(book.title)}
                                disabled={likedBooks.includes(book.title)}
                              >
                                {likedBooks.includes(book.title) ? '👍 Saved' : '👍 Like'}
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
            
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
