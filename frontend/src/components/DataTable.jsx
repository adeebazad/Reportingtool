export default function DataTable({ data }) {
  if (!data || data.length === 0) return <p className="text-slate-500 italic">No data to display.</p>;

  const headers = Object.keys(data[0]);

  return (
    <div className="overflow-hidden rounded-xl border border-slate-800 shadow-lg mt-6">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-800">
          <thead className="bg-slate-900">
            <tr>
              {headers.map((h) => (
                <th key={h} className="px-6 py-3 text-left text-xs font-medium text-slate-400 uppercase tracking-wider">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="bg-slate-900/50 divide-y divide-slate-800">
            {data.map((row, i) => (
              <tr key={i} className="hover:bg-slate-800/50 transition-colors">
                {headers.map((h) => (
                  <td key={h} className="px-6 py-4 whitespace-nowrap text-sm text-slate-300">
                    {row[h]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
