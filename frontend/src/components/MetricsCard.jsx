import React from 'react';

export default function MetricsCard({ metrics = {} }) {
  if (!metrics || Object.keys(metrics).length === 0) return (
    <div className="p-3 bg-white rounded shadow"><div className="text-sm text-gray-500">No metrics</div></div>
  );
  return (
    <div className="p-4 bg-white rounded shadow">
      <h3 className="font-semibold">Performance Metrics</h3>
      <div className="mt-2 grid grid-cols-2 gap-2 text-sm">
        {Object.entries(metrics).map(([k, v]) => (
          <div key={k} className="flex justify-between border-b py-1">
            <div className="text-gray-700">{k}</div>
            <div className="font-medium">{String(v)}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
