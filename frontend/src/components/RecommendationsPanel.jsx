import React from 'react';

export default function RecommendationsPanel({ items = [] }) {
  if (!items || items.length === 0) return (
    <div className="p-3 bg-white rounded shadow"><div className="text-sm text-gray-500">No recommendations</div></div>
  );
  return (
    <div className="p-4 bg-white rounded shadow">
      <h3 className="font-semibold">Recommendations</h3>
      <ul className="list-disc pl-5 mt-2 text-sm">
        {items.map((r, i) => <li key={i}>{r}</li>)}
      </ul>
    </div>
  );
}
