import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import api from '../utils/api';

const stages = ['Initial', 'Stage 1', 'Stage 2', 'Stage 3', 'Final'];
const money = value => `₹${Number(value).toLocaleString('en-IN')}`;
const state = percentage => percentage === 100 ? 'Completed' : percentage > 0 ? 'In progress' : 'Not started';

export default function WorkTracking({ project, categories, onUpdated }) {
  const [selected, setSelected] = useState(null);
  const [completion, setCompletion] = useState('0');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [canEdit, setCanEdit] = useState(false);
  useEffect(() => {
    api.get('/users/me').then(({ data }) => setCanEdit(data.is_active && ['Admin', 'Manager'].includes(data.role))).catch(() => setCanEdit(false));
  }, []);
  const total = categories.reduce((sum, c) => sum + c.quoted_amount, 0);
  const open = category => {
    setSelected(category);
    setCompletion(String(category.completion));
    setNotes(category.notes || '');
  };
  const save = async event => {
    event.preventDefault();
    setSaving(true);
    try {
      await api.put(`/work/${selected.id}`, { completion: Number(completion), notes });
      setSelected(null);
      onUpdated();
      toast.success('Work progress saved');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Unable to save progress');
    } finally {
      setSaving(false);
    }
  };
  const th = { padding: '0.8rem', whiteSpace: 'nowrap', textAlign: 'right' };
  const td = { ...th, borderTop: '1px solid var(--border-color)' };
  return <div>
    <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '1rem', marginBottom: '1rem' }}>
      <div><h3>Work categories and quotation</h3><p style={{ color: 'var(--text-secondary)' }}>Track each category separately. Payment amounts below follow the quotation and do not indicate money received.</p></div>
      <div className="card" style={{ padding: '1rem' }}><strong>{project.progress_percentage}% overall</strong><div>{categories.filter(c => c.completion === 100).length} of {categories.length} categories completed</div></div>
    </div>
    <p style={{ color: 'var(--text-secondary)', marginBottom: '1rem' }}>Overall completion is weighted by each category’s quoted amount. Open a category for its specifications and update history. Record actual collections in Payment Schedules.</p>
    <div className="card" style={{ padding: 0, overflowX: 'auto' }}>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.875rem' }}>
        <caption style={{ textAlign: 'left', padding: '1rem', fontWeight: 600 }}>Quotation payment breakdown — amounts in rupees</caption>
        <thead><tr style={{ background: 'var(--bg-color)' }}>
          <th style={{ ...th, textAlign: 'left' }}>Work category</th><th style={th}>Quoted amount</th>
          {stages.map(stage => <th key={stage} style={th}>{stage}</th>)}<th style={th}>Progress</th><th style={th}>Details</th>
        </tr></thead>
        <tbody>{categories.map(category => <tr key={category.id}>
          <td style={{ ...td, textAlign: 'left' }}><strong>{category.name}</strong><div style={{ color: 'var(--text-secondary)' }}>{state(category.completion)}</div></td>
          <td style={td}>{money(category.quoted_amount)}</td>
          {stages.map(stage => <td key={stage} style={td}>{category.payment_breakdown[stage] ? money(category.payment_breakdown[stage]) : '—'}</td>)}
          <td style={td}><strong>{category.completion}%</strong><div style={{ height: 6, background: 'var(--border-color)', borderRadius: 4, marginTop: 6, minWidth: 80 }}><div style={{ width: `${category.completion}%`, height: '100%', background: 'var(--success)', borderRadius: 4 }} /></div></td>
          <td style={td}><button className="btn btn-secondary" onClick={() => open(category)} aria-label={`Open ${category.name}`}>{canEdit ? 'View / Update' : 'View'}</button></td>
        </tr>)}</tbody>
        <tfoot><tr style={{ fontWeight: 700 }}><td style={{ ...td, textAlign: 'left' }}>Grand total</td><td style={td}>{money(total)}</td>{stages.map(stage => <td style={td} key={stage}>{money(categories.reduce((sum, c) => sum + (c.payment_breakdown[stage] || 0), 0))}</td>)}<td colSpan={2} style={td}>{project.progress_percentage}% overall</td></tr></tfoot>
      </table>
    </div>
    {selected && <div role="dialog" aria-modal="true" aria-labelledby="work-title" style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.5)', display: 'flex', justifyContent: 'center', alignItems: 'center', padding: '1rem', zIndex: 50 }}>
      <div className="card" style={{ width: '100%', maxWidth: 680, maxHeight: '90vh', overflowY: 'auto' }}>
        <h3 id="work-title">{selected.name}</h3><p>{money(selected.quoted_amount)} · {state(selected.completion)}</p>
        <h4 style={{ marginTop: '1rem' }}>Quotation specifications</h4><p style={{ whiteSpace: 'pre-line', margin: '0.5rem 0 1rem', lineHeight: 1.6 }}>{selected.specifications || 'See the quotation in Documents.'}</p>
        {canEdit && <form onSubmit={save}>
          <div className="input-group"><label htmlFor="work-completion">Current category completion (%)</label><input id="work-completion" className="input" type="number" min="0" max="100" step="1" required value={completion} onChange={e => setCompletion(e.target.value)} /><small>Enter the total completed percentage for this category. For example, change 20 to 30 when it reaches 30%.</small></div>
          <div className="input-group"><label htmlFor="work-notes">Site notes</label><textarea id="work-notes" className="textarea" rows={3} maxLength={5000} value={notes} onChange={e => setNotes(e.target.value)} placeholder="Work completed, floor or room, pending items…" /></div>
          <button className="btn btn-primary" disabled={saving}>{saving ? 'Saving…' : 'Save progress'}</button>
        </form>}
        <h4 style={{ margin: '1.5rem 0 0.75rem' }}>Update history</h4>
        {!selected.history.length && <p style={{ color: 'var(--text-secondary)' }}>No work updates recorded yet.</p>}
        {selected.history.map(update => <div key={update.id} style={{ padding: '0.75rem 0', borderTop: '1px solid var(--border-color)' }}>
          <strong>{update.previous_completion}% → {update.completion}%</strong><div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{new Date(`${update.update_date}Z`).toLocaleString('en-IN')} · {update.updated_by}</div><p style={{ whiteSpace: 'pre-line' }}>{update.notes}</p>
        </div>)}
        <button type="button" className="btn btn-secondary" disabled={saving} style={{ marginTop: '1rem' }} onClick={() => setSelected(null)}>Close</button>
      </div>
    </div>}
  </div>;
}
