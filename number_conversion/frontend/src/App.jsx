import { useEffect, useState } from "react";
import "./App.css";

const NUMBERS = [10, 20, 30, 40, 50];
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:5000";

function App() {
  const [selected, setSelected] = useState([]);
  const [hexadecimal, setHexadecimal] = useState("");
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const sum = selected.reduce((total, number) => total + number, 0);

  function handleCheckboxChange(number) {
    setSelected((current) =>
      current.includes(number)
        ? current.filter((item) => item !== number)
        : [...current, number].sort((a, b) => a - b)
    );
    setHexadecimal("");
    setError("");
  }

  async function fetchHistory() {
    try {
      const response = await fetch(`${API_URL}/api/calculator/history`);
      if (!response.ok) {
        throw new Error("Could not load calculation history.");
      }
      const data = await response.json();
      setHistory(data);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    fetchHistory();
  }, []);

  async function convertToHexadecimal() {
    if (selected.length < 2) {
      setError("Please select at least two numbers.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await fetch(`${API_URL}/api/calculator/convert`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ numbers: selected })
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Conversion failed.");
      }

      setHexadecimal(data.hexadecimal);
      await fetchHistory();
    } catch (err) {
      setError(err.message || "Unable to connect to the backend.");
    } finally {
      setLoading(false);
    }
  }

  function clearSelection() {
    setSelected([]);
    setHexadecimal("");
    setError("");
  }

  return (
    <main className="page">
      <section className="calculator-card">
        <p className="eyebrow">MERN STACK PROJECT</p>
        <h1>Number Calculator</h1>
        <p className="subtitle">
          Select numbers, calculate their sum, and convert it to hexadecimal.
        </p>

        <h2>Select numbers</h2>
        <div className="number-grid">
          {NUMBERS.map((number) => (
            <label className="number-option" key={number}>
              <input
                type="checkbox"
                checked={selected.includes(number)}
                onChange={() => handleCheckboxChange(number)}
              />
              <span>{number}</span>
            </label>
          ))}
        </div>

        <div className="result-panel">
          <div className="result-row">
            <span>Selected numbers</span>
            <strong>{selected.length ? selected.join(" + ") : "None"}</strong>
          </div>
          <div className="result-row">
            <span>Sum</span>
            <strong className="sum-value">
              {selected.length >= 2 ? sum : "Select 2 or more"}
            </strong>
          </div>

          <div className="actions">
            <button
              className="convert-button"
              onClick={convertToHexadecimal}
              disabled={selected.length < 2 || loading}
            >
              {loading ? "Converting..." : "Convert to Hexadecimal"}
            </button>
            <button className="clear-button" onClick={clearSelection}>
              Clear
            </button>
          </div>

          {hexadecimal && (
            <div className="hex-result" aria-live="polite">
              <span>Hexadecimal result</span>
              <strong>{hexadecimal}</strong>
              <small>Base 16</small>
            </div>
          )}

          {error && <p className="error-message" role="alert">{error}</p>}
        </div>
      </section>

      <section className="history-card">
        <div className="history-heading">
          <div>
            <p className="eyebrow">SAVED IN MONGODB</p>
            <h2>Calculation history</h2>
          </div>
          <button className="refresh-button" onClick={fetchHistory}>
            Refresh
          </button>
        </div>

        {history.length === 0 ? (
          <p className="empty-message">No calculations saved yet.</p>
        ) : (
          <div className="history-list">
            {history.map((item) => (
              <article className="history-item" key={item._id}>
                <div>
                  <strong>{item.numbers.join(" + ")}</strong>
                  <small>
                    {new Date(item.createdAt).toLocaleString()}
                  </small>
                </div>
                <div className="history-values">
                  <span>Sum: {item.sum}</span>
                  <strong>Hex: {item.hexadecimal}</strong>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
      <footer>Built with MongoDB, Express, React and Node.js</footer>
    </main>
  );
}

export default App;
