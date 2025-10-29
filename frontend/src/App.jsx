import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import Navbar from "./components/Navbar";
import Dashboard from "./pages/Dashboard";
import DataSources from "./pages/DataSources";
import QueryDashboard from "./pages/QueryDashboard";
import ReportGenerator from "./pages/ReportGenerator";

export default function App() {
  return (
    <Router>
      <Navbar />
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/data" element={<DataSources />} />
        <Route path="/query" element={<QueryDashboard />} />
        <Route path="/report" element={<ReportGenerator />} />
      </Routes>
    </Router>
  );
}
