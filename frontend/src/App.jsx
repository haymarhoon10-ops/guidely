import { useState } from "react";
import Navbar from "./components/Navbar";
import AdminPage from "./pages/AdminPage";
import MetricsPage from "./pages/MetricsPage";
import SearchPage from "./pages/SearchPage";

export default function App() {
  const [activePage, setActivePage] = useState("search");
  const [auth, setAuth] = useState({ role: "reader", token: "" });

  return (
    <div className="app-shell">
      <Navbar
        activePage={activePage}
        onNavigate={setActivePage}
        auth={auth}
        onAuthChange={setAuth}
      />
      <main className="main-content">
        {activePage === "search" && <SearchPage />}
        {activePage === "admin" && <AdminPage auth={auth} />}
        {activePage === "metrics" && <MetricsPage />}
      </main>
    </div>
  );
}
