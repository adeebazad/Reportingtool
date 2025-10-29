export default function DataTable({ data }) {
  if (!data || data.length === 0) return <p>No data to display.</p>;

  const headers = Object.keys(data[0]);

  return (
    <div className="overflow-auto mt-4">
      <table className="min-w-full border border-gray-300">
        <thead>
          <tr className="bg-gray-100">
            {headers.map((h) => (
              <th key={h} className="border px-4 py-2">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((row, i) => (
            <tr key={i} className={i % 2 === 0 ? "bg-white" : "bg-gray-50"}>
              {headers.map((h) => (
                <td key={h} className="border px-4 py-2">{row[h]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
