import React, { useEffect, useState } from 'react';
import { listTemplates, createTemplate, deleteTemplate } from '../api';

export default function TemplateManager({ onApply }) {
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(false);
  const [name, setName] = useState('');
  const [desc, setDesc] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const res = await listTemplates();
      // backend returns { status: 'success', templates: [...] }
      const body = res && res.data ? res.data : res;
      if (body && Array.isArray(body.templates)) setTemplates(body.templates);
      else if (Array.isArray(body)) setTemplates(body);
      else setTemplates([]);
    } catch (err) {
      console.error('Failed to load templates', err);
    } finally { setLoading(false); }
  }

  useEffect(()=>{ load(); }, []);

  const handleCreate = async () => {
    if (!name) return alert('Provide template name');
    const body = { name, description: desc, sections: [] };
    try {
      await createTemplate(body);
      setName(''); setDesc('');
      load();
    } catch { alert('Failed to create template'); }
  }

  const handleDelete = async (id) => {
    if (!confirm('Delete template?')) return;
    try { await deleteTemplate(id); load(); } catch{ alert('Delete failed'); }
  }

  return (
    <div className="p-3 bg-white rounded shadow">
      <h4 className="font-semibold mb-2">Templates</h4>
      <div className="space-y-2">
        <div className="grid grid-cols-2 gap-2">
          <input placeholder="name" value={name} onChange={(e)=>setName(e.target.value)} className="border p-1 rounded" />
          <input placeholder="description" value={desc} onChange={(e)=>setDesc(e.target.value)} className="border p-1 rounded" />
        </div>
        <div className="flex gap-2">
          <button className="px-2 py-1 bg-blue-600 text-white rounded" onClick={handleCreate}>Create</button>
          <button className="px-2 py-1 bg-gray-200 rounded" onClick={load}>Refresh</button>
        </div>
        <div className="mt-2 max-h-40 overflow-auto">
          {loading && <div className="text-sm text-gray-500">Loading...</div>}
          {templates.map(t => (
            <div key={t.id} className="flex items-center justify-between border-b py-1">
              <div>
                <div className="font-medium">{t.name}</div>
                <div className="text-xs text-gray-600">{t.description}</div>
              </div>
              <div className="flex gap-2">
                <button onClick={()=> onApply && onApply(t)} className="text-sm text-green-600">Apply</button>
                <button onClick={()=>handleDelete(t.id)} className="text-sm text-red-600">Delete</button>
              </div>
            </div>
          ))}
          {!loading && templates.length===0 && <div className="text-sm text-gray-500">No templates</div>}
        </div>
      </div>
    </div>
  );
}
