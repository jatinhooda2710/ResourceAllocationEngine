import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Archive, HeartPulse, LayoutGrid, Monitor } from 'lucide-react';
import { ArchiveView } from './Archive.jsx';
import { ComparisonView } from './Comparison.jsx';
import './styles.css';

function App() {
  const [archive, setArchive] = useState(() => window.location.hash === '#archive');
  useEffect(() => {
    const update = () => setArchive(window.location.hash === '#archive');
    window.addEventListener('hashchange', update);
    return () => window.removeEventListener('hashchange', update);
  }, []);

  return (
    <>
      <header className="topbar">
        <div className="frame topbar-inner">
          <a className="brand" href="#comparison">
            <span className="brand-mark"><HeartPulse size={21} aria-hidden="true" /></span>
            <span>Care<span className="brand-second">Dispatch</span></span>
          </a>
          <nav className="topnav" aria-label="Workspace">
            <a href="#comparison" aria-current={archive ? undefined : 'page'}>
              <LayoutGrid size={16} aria-hidden="true" /> Comparison
            </a>
            <a href="#archive" aria-current={archive ? 'page' : undefined}>
              <Archive size={16} aria-hidden="true" /> Experiment archive
            </a>
          </nav>
          <span className="local-label"><Monitor size={15} aria-hidden="true" /> Local workspace</span>
        </div>
      </header>
      <main className="frame workspace" id="workspace">
        {archive ? <ArchiveView /> : <ComparisonView />}
      </main>
      <footer className="frame footer">CareDispatch <span>Home healthcare allocation engine</span></footer>
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);
