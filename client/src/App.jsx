import { Routes, Route } from 'react-router-dom';
import { Navbar } from './components/Navbar.jsx';
import { HomePage } from './pages/HomePage.jsx';

export default function App() {
  return (
    <>
      <Navbar />
      <main className="container">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="*" element={<HomePage />} />
        </Routes>
      </main>
    </>
  );
}
