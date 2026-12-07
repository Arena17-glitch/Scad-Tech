import { useCallback, useEffect, useState } from 'react';
import { recordsApi } from '../api/records.api.js';
import { formatExpression } from '../utils/expressionInput.js';

function formatOwner(owner) {
  if (!owner) return 'Guest';
  if (typeof owner === 'object') {
    return owner.name ? `${owner.name} (${owner.email})` : owner._id;
  }
  return String(owner);
}

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleString();
}

export function RecordsPage() {
  const [data, setData] = useState({
    connected: false,
    database: null,
    calculations: [],
    users: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showJson, setShowJson] = useState(false);

  const loadRecords = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await recordsApi.list();
      setData(res.data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRecords();
  }, [loadRecords]);

  return (
    <section className="card">
      <div className="records-header">
        <div>
          <h1 className="records-title">Database Records</h1>
          <p className="history-caption">
            {data.connected
              ? `Database: ${data.database} (${data.calculations.length} calculations, ${data.users.length} users)`
              : 'Database disconnected'}
          </p>
        </div>
        <div className="records-actions">
          <button
            type="button"
            className="secondary small-btn"
            onClick={() => setShowJson((prev) => !prev)}
          >
            {showJson ? 'Table View' : 'Raw JSON'}
          </button>
          <button
            type="button"
            className="small-btn"
            onClick={loadRecords}
            disabled={loading}
          >
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>
      </div>

      {error && <p className="error">{error}</p>}

      {showJson ? (
        <pre className="json-view">{JSON.stringify(data, null, 2)}</pre>
      ) : (
        <>
          <h2 className="records-section-title">
            Calculations ({data.calculations.length})
          </h2>
          {data.calculations.length === 0 ? (
            <p className="history-empty">No calculation records in MongoDB yet.</p>
          ) : (
            <div className="table-wrap">
              <table className="records-table">
                <thead>
                  <tr>
                    <th>Expression</th>
                    <th>Result</th>
                    <th>Owner</th>
                    <th>Created</th>
                    <th>ID</th>
                  </tr>
                </thead>
                <tbody>
                  {data.calculations.map((calc) => (
                    <tr key={calc._id}>
                      <td>{formatExpression(calc.expression)}</td>
                      <td>
                        <strong>{calc.result}</strong>
                      </td>
                      <td>{formatOwner(calc.owner)}</td>
                      <td>{formatDate(calc.createdAt)}</td>
                      <td className="mono">{calc._id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <h2 className="records-section-title">Users ({data.users.length})</h2>
          {data.users.length === 0 ? (
            <p className="history-empty">No registered users in MongoDB yet.</p>
          ) : (
            <div className="table-wrap">
              <table className="records-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Created</th>
                    <th>ID</th>
                  </tr>
                </thead>
                <tbody>
                  {data.users.map((u) => (
                    <tr key={u._id}>
                      <td>{u.name}</td>
                      <td>{u.email}</td>
                      <td>{u.role}</td>
                      <td>{formatDate(u.createdAt)}</td>
                      <td className="mono">{u._id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}
