import { Link } from "react-router-dom";

export default function Navbar() {
  return (
    <nav className="bg-gray-800 text-white px-6 py-4 flex justify-between items-center">
      <h1 className="text-xl font-bold">NEC Reporting Tool</h1>
      <div className="space-x-4">
        <Link to="/" className="hover:text-gray-300">Dashboard</Link>
        <Link to="/data" className="hover:text-gray-300">Data Sources</Link>
        <Link to="/report" className="hover:text-gray-300">Report Generator</Link>
      </div>
    </nav>
  );
}
