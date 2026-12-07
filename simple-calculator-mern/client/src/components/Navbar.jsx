import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';

export function Navbar() {
  const { user, logout } = useAuth();

  return (
    <header className="nav">
      <Link to="/">
        <strong>MERN Calculator</strong>
      </Link>
      <nav className="nav-links">
        <Link to="/">Calculator</Link>
        <Link to="/records">Database Records</Link>
        {user ? (
          <>
            <span>{user.name}</span>
            <button type="button" className="secondary" onClick={logout}>
              Logout
            </button>
          </>
        ) : (
          <>
            <Link to="/login">Login</Link>
            <Link to="/register">Register</Link>
          </>
        )}
      </nav>
    </header>
  );
}

