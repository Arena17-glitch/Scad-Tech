import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiFetch } from '../api/client.js';

export function Navbar() {
  const [dbStatus, setDbStatus] = useState('checking');

  useEffect(() => {
    let active = true;
    apiFetch('/health')
      .then((res) => {
        if (active) setDbStatus(res.database || 'connected');
      })
      .catch(() => {
        if (active) setDbStatus('offline');
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <header className="nav">
      <Link to="/">
        <strong>TimeShift Calendar</strong>
      </Link>
      <nav className="nav-links">
        <span className="nav-status">
          MongoDB:{' '}
          <strong className={dbStatus === 'connected' ? 'status-ok' : 'status-warn'}>
            {dbStatus}
          </strong>
        </span>
      </nav>
    </header>
  );
}
