import React from 'react';

export default function ExecutiveSummaryCard({ text, onSaveTemplate, compact = false }) {
  if (!text) return null;
  const short = text.length > 600 ? text.slice(0, 600) + '…' : text;
  return (
    <div className="p-4 bg-white rounded shadow">
      <div className="flex justify-between items-start">
        <h3 className="font-semibold">Executive Summary</h3>
        <div className="space-x-2">
          {onSaveTemplate && <button onClick={() => onSaveTemplate()} className="text-sm text-blue-600">Save</button>}
        </div>
      </div>
      <p className="mt-2 text-sm leading-relaxed">{compact ? short : text}</p>
    </div>
  );
}
