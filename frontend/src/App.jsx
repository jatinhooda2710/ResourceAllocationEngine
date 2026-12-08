import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Archive, HeartPulse, LayoutGrid, Monitor } from 'lucide-react';
import { ArchiveView } from './Archive.jsx';
import { ComparisonView } from './Comparison.jsx';
import { ShiftView } from './ShiftView.jsx';
import './styles.css';

function App() {
  const [page, setPage] = useState(() => window.location.hash);
  useEffect(() => {
    const update = () => setPage(window.location.hash);
    window.addEventListener('hashchange', update);
    return () => window.removeEventListener('hashchange', update);
  }, []);

  return (
    <>
      <header className="topbar">
        <div className="frame topbar-inner">
          <a className="brand" href="#shift">
            <span className="brand-mark"><HeartPulse size={21} aria-hidden="true" /></span>
            <span>Care<span className="brand-second">Dispatch</span></span>
          </a>
          <nav className="topnav" aria-label="Workspace">
            <a href="#shift" aria-current={page !== '#archive' && page !== '#comparison' ? 'page' : undefined}>
              <LayoutGrid size={16} aria-hidden="true" /> Shift planning
            </a>
            <a href="#archive" aria-current={page === '#archive' || page === '#comparison' ? 'page' : undefined}>
              <Archive size={16} aria-hidden="true" /> Experiment archive
            </a>
          </nav>
          <span className="local-label"><Monitor size={15} aria-hidden="true" /> Local workspace</span>
        </div>
      </header>
      <main className="frame workspace" id="workspace">
        {page === '#archive' ? <ArchiveView /> : page === '#comparison' ? <ComparisonView /> : <ShiftView />}
      </main>
      <footer className="frame footer">CareDispatch <span>Home healthcare allocation engine</span></footer>
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);
