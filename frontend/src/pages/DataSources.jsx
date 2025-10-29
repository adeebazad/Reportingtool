import { useEffect, useState } from "react";
import DatabaseCard from "../components/DatabaseCard";
import { getDatabases, getTables } from "../api";

export default function DataSources({ onTableClick }) {
  const [databases, setDatabases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedDb, setSelectedDb] = useState(null);
  const [tables, setTables] = useState([]);
  const [tablesLoading, setTablesLoading] = useState(false);

  useEffect(() => {
    getDatabases()
      .then((res) => setDatabases(res.data))
      .catch((err) => console.error(err))
      .finally(() => setLoading(false));
  }, []);

  const handleDatabaseClick = (dbName) => {
    setSelectedDb(dbName);
    setTables([]);
    setTablesLoading(true);

    getTables(dbName)
      .then((res) => setTables(res.data.tables || []))
      .catch((err) => console.error(err))
      .finally(() => setTablesLoading(false));
  };

  const handleTableClick = (tableName) => {
    if (onTableClick && selectedDb) {
      // Include database in fully qualified table name
      const fullTableName = `${selectedDb}.${tableName}`;
      onTableClick(fullTableName);
    }
  };

  if (loading) return <p className="p-6">Loading databases...</p>;

  return (
    <div className="p-6">
      <h2 className="text-2xl font-semibold mb-4">Data Sources</h2>

      {/* Database List */}
      <div className="grid grid-cols-2 gap-4">
        {databases.map((db, i) => (
          <div
            key={i}
            className={`cursor-pointer p-4 border rounded hover:bg-gray-100 ${
              selectedDb === db.name ? "bg-gray-200" : ""
            }`}
            onClick={() => handleDatabaseClick(db.name)}
          >
            <DatabaseCard {...db} />
          </div>
        ))}
      </div>

      {/* Tables List */}
      {selectedDb && (
        <div className="mt-6">
          <h3 className="text-xl font-semibold mb-2">Tables in {selectedDb}</h3>
          {tablesLoading ? (
            <p>Loading tables...</p>
          ) : tables.length > 0 ? (
            <ul className="list-disc pl-5">
              {tables.map((table, i) => (
                <li
                  key={i}
                  className="cursor-pointer hover:text-blue-600"
                  onClick={() => handleTableClick(table)}
                >
                  {table}
                </li>
              ))}
            </ul>
          ) : (
            <p>No tables found.</p>
          )}
        </div>
      )}
    </div>
  );
}
