import React, { useState } from 'react';
import { createSchedule } from '../api';

export default function SchedulerModal({ isOpen, onClose, template, query, db, table }) {
  const [emails, setEmails] = useState('');
  const [type, setType] = useState('daily');
  const [time, setTime] = useState('09:00');
  const [date, setDate] = useState('');
  const [loading, setLoading] = useState(false);

  if (!isOpen) return null;

  const handleCreate = async () => {
    if (!emails) return alert('Add at least one email');
    // Build payload expected by backend scheduler_service
    const recipient = emails.trim();
    let meta = {
      name: `Report - ${template?.name || table || 'manual'}`,
      template_id: template?.id || null,
      query: query || null,
      db: db || null,
      table: table || null,
      email: recipient,
    };
    if (type === 'once') {
      if (!date) return alert('Select date for one-time schedule');
      // combine date + time into ISO-like string (backend will attach TZ)
      const runAt = `${date}T${time}:00`;
      meta.type = 'once';
      meta.run_at = runAt;
    } else if (type === 'daily') {
      const [hh, mm] = (time || '09:00').split(':');
      meta.type = 'daily';
      meta.hour = Number(hh || 9);
      meta.minute = Number(mm || 0);
    } else if (type === 'event') {
      meta.type = 'event';
      meta.interval_min = 5; // default poll frequency
    }
    setLoading(true);
    try {
      const res = await createSchedule(meta);
      alert('Scheduled: ' + (res.data.job_id || 'ok'));
      onClose();
    } catch (e) {
      console.error(e); alert('Failed to schedule');
    } finally { setLoading(false); }
  }

  return (
    <div className="fixed inset-0 bg-black/30 flex items-center justify-center">
      <div className="bg-white p-4 rounded w-96">
        <h3 className="font-semibold mb-2">Create Schedule</h3>
        <div className="space-y-2">
          <label className="block text-sm">Recipients (comma separated)</label>
          <input className="w-full border p-2 rounded" value={emails} onChange={(e)=>setEmails(e.target.value)} />

          <label className="block text-sm">Frequency</label>
          <select className="w-full border p-2 rounded" value={type} onChange={(e)=>setType(e.target.value)}>
            <option value="once">Once (date)</option>
            <option value="daily">Daily</option>
            <option value="event">On new data (poll)</option>
          </select>

          {type === 'once' && (
            <input type="date" className="w-full border p-2 rounded" value={date} onChange={(e)=>setDate(e.target.value)} />
          )}
          <label className="block text-sm">Time</label>
          <input type="time" className="w-full border p-2 rounded" value={time} onChange={(e)=>setTime(e.target.value)} />
        </div>
        <div className="mt-3 flex gap-2 justify-end">
          <button className="px-3 py-1 bg-gray-200 rounded" onClick={onClose}>Cancel</button>
          <button className="px-3 py-1 bg-blue-600 text-white rounded" onClick={handleCreate} disabled={loading}>{loading? 'Saving...' : 'Create'}</button>
        </div>
      </div>
    </div>
  );
}
