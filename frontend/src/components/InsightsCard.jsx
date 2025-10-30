import React, { useState } from 'react';

function TabButton({ active, onClick, children }) {
  return (
    <button
      onClick={onClick}
      className={`px-3 py-1 rounded ${active ? 'bg-indigo-600 text-white' : 'bg-gray-100 text-gray-700'}`}
    >
      {children}
    </button>
  );
}

export default function InsightsCard({ execSummary = '', metrics = {}, recommendations = [], onSave }) {
  const [tab, setTab] = useState('summary');

  return (
    <div className="p-4 bg-white rounded-lg shadow-md">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-semibold">AI Insights</h3>
          <div className="text-xs text-gray-500">Executive summary, key metrics and recommendations</div>
        </div>
        <div className="flex items-center gap-2">
          <TabButton active={tab === 'summary'} onClick={() => setTab('summary')}>Summary</TabButton>
          <TabButton active={tab === 'metrics'} onClick={() => setTab('metrics')}>Metrics</TabButton>
          <TabButton active={tab === 'recs'} onClick={() => setTab('recs')}>Recommendations</TabButton>
        </div>
      </div>

      <div className="mt-3">
        {tab === 'summary' && (
          <div className="text-sm leading-relaxed text-gray-800">
            {execSummary ? (
              <p>{execSummary}</p>
            ) : (
              <p className="text-gray-400">No executive summary available. Run analysis to generate insights.</p>
            )}
          </div>
        )}

        {tab === 'metrics' && (
          <div className="grid grid-cols-2 gap-2 text-sm mt-1">
            {metrics && Object.keys(metrics).length > 0 ? (
              Object.entries(metrics).map(([k, v]) => (
                <div key={k} className="flex justify-between items-center border-b py-2">
                  <div className="text-gray-700">{k}</div>
                  <div className="font-medium">{String(v)}</div>
                </div>
              ))
            ) : (
              <div className="text-gray-400 col-span-2">No metrics available.</div>
            )}
          </div>
        )}

        {tab === 'recs' && (
          <div className="mt-1 text-sm">
            {recommendations && recommendations.length > 0 ? (
              <ul className="list-disc pl-5 space-y-1 text-gray-800">
                {recommendations.map((r, i) => <li key={i}>{r}</li>)}
              </ul>
            ) : (
              <div className="text-gray-400">No recommendations provided.</div>
            )}
          </div>
        )}
      </div>

      <div className="mt-4 flex justify-end gap-2">
        {onSave && <button onClick={() => onSave()} className="px-3 py-1 bg-green-600 text-white rounded">Save Template</button>}
        <button onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })} className="px-3 py-1 bg-gray-100 rounded">Top</button>
      </div>
    </div>
  );
}
