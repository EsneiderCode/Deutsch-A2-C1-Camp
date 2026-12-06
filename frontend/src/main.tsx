import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import "./index.css";
import { SettingsProvider } from "./lib/settings";
import CardsPage from "./pages/CardsPage";
import DailyPage from "./pages/DailyPage";
import HistoryPage from "./pages/HistoryPage";
import WritingPage from "./pages/WritingPage";
import DiagnosticPage from "./pages/DiagnosticPage";
import HomePage from "./pages/HomePage";
import LessonPage from "./pages/LessonPage";
import LibraryPage from "./pages/LibraryPage";
import ReaderPage from "./pages/ReaderPage";
import ReviewPage from "./pages/ReviewPage";
import SettingsPage from "./pages/SettingsPage";

function Nav() {
  const link = ({ isActive }: { isActive: boolean }) =>
    `rounded-md px-3 py-1.5 text-sm transition ${isActive ? "bg-zinc-800 text-white" : "text-zinc-400 hover:text-zinc-100"}`;
  return (
    <header className="sticky top-0 z-30 border-b border-zinc-900 bg-zinc-950/85 backdrop-blur">
      <nav className="mx-auto flex max-w-6xl items-center gap-1 overflow-x-auto px-4 py-2.5">
        <NavLink to="/" className="mr-4 flex items-center gap-2 font-semibold tracking-tight">
          <span className="flex h-6 w-6 flex-col overflow-hidden rounded">
            <span className="flex-1 bg-zinc-900" />
            <span className="flex-1 bg-red-600" />
            <span className="flex-1 bg-amber-400" />
          </span>
          Deutsch Hub
        </NavLink>
        <NavLink to="/" end className={link}>Hoy</NavLink>
        <NavLink to="/ruta" className={link}>Ruta</NavLink>
        <NavLink to="/repaso" className={link}>Repaso</NavLink>
        <NavLink to="/biblioteca" className={link}>Biblioteca</NavLink>
        <NavLink to="/escritura" className={link}>Escritura</NavLink>
        <NavLink to="/tarjetas" className={link}>Tarjetas</NavLink>
        <div className="flex-1" />
        <NavLink to="/historial" className={link}>Historial</NavLink>
        <NavLink to="/ajustes" className={link}>Ajustes</NavLink>
      </nav>
    </header>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <SettingsProvider>
      <BrowserRouter>
        <Nav />
        <main className="mx-auto max-w-6xl px-4 pb-24 pt-6">
          <Routes>
            <Route path="/" element={<DailyPage />} />
            <Route path="/ruta" element={<HomePage />} />
            <Route path="/escritura" element={<WritingPage />} />
            <Route path="/historial" element={<HistoryPage />} />
            <Route path="/diagnostico" element={<DiagnosticPage />} />
            <Route path="/leccion/:id" element={<LessonPage />} />
            <Route path="/biblioteca" element={<LibraryPage />} />
            <Route path="/leer/:id" element={<ReaderPage />} />
            <Route path="/repaso" element={<ReviewPage />} />
            <Route path="/tarjetas" element={<CardsPage />} />
            <Route path="/ajustes" element={<SettingsPage />} />
          </Routes>
        </main>
      </BrowserRouter>
    </SettingsProvider>
  </StrictMode>,
);
