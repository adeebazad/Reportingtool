import { useState } from "react";
import DataSources from "../pages/DataSources";
import QueryEditor from "../components/QueryEditor";
import DataTable from "../components/DataTable";
import ExportPDF from "../components/ExportPDF";

export default function QueryDashboard() {
  const [data, setData] = useState([]);
  const [selectedTable, setSelectedTable] = useState(""); // optional: for clicking table to auto-fill query

  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <div className="w-80 border-r overflow-y-auto">
        <DataSources onTableClick={setSelectedTable} />
      </div>

      {/* Main content */}
      <div className="flex-1 p-6 overflow-auto">
        <h2 className="text-2xl font-semibold mb-4">SQL Query Dashboard</h2>
        
        <QueryEditor
          onData={setData}
          selectedTable={selectedTable} // optional: auto-fill query if table clicked
        />
        
        <DataTable data={data} />
        {data.length > 0 && <ExportPDF data={data} />}
      </div>
    </div>
  );
}
