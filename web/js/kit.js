import { onMounted, reactive } from 'vue';

export const page = JSON.parse(document.getElementById('page').textContent);
export const num = n => Number(n || 0).toLocaleString('en');
export const plural = (n, one) => num(n) + ' ' + one + (Number(n) === 1 ? '' : 's');
export const wikiUrl = (site, title) => site + '/wiki/' + encodeURIComponent(title.replace(/ /g, '_')).replace(/%2F/g, '/').replace(/%3A/g, ':');
export const enwiki = title => wikiUrl('https://en.wikipedia.org', title);

const units = [['year', 31557600], ['month', 2629800], ['day', 86400], ['hour', 3600], ['minute', 60]];
const words = new Intl.RelativeTimeFormat('en');
export function ago(time) {
  const s = (new Date(time) - Date.now()) / 1000;
  const [unit, size] = units.find(([, n]) => Math.abs(s) >= n) || [];
  return unit ? words.format(Math.trunc(s / size), unit) : s > 0 ? 'in a moment' : 'just now';
}

export function download(name, rows) {
  // a title like =1+1 would run as a formula
  const cell = v => '"' + String(v ?? '').replace(/^(?=[=+\-@])/, "'").replace(/"/g, '""') + '"';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\ufeff' + rows.map(r => r.map(cell).join(',')).join('\n')], { type: 'text/csv' }));
  a.download = name + '.csv'; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export const copy = async text => { try { await navigator.clipboard.writeText(text); return true; } catch (e) { return false; } };

// the form of a tool and its answer. what's in the form is kept in the address, so it can be shared.
// open: run without a click
export function useTool(fields, { open = false } = {}) {
  const params = new URLSearchParams(location.search), form = {};
  for (const [k, v] of Object.entries(fields)) form[k] = !params.has(k) ? v : typeof v === 'boolean' ? params.get(k) === '1' : Array.isArray(v) ? params.get(k).split(',').filter(Boolean) : params.get(k);
  const tool = reactive({ form, busy: false, error: '', data: null, run });

  // fresh: don't take the kept answer
  async function run(fresh) {
    const sent = new URLSearchParams(), kept = new URLSearchParams();
    for (const [k, v] of Object.entries(tool.form)) {
      const text = typeof v === 'boolean' ? (v ? '1' : '') : String(v).trim();
      sent.set(k, text);
      if (text !== (fields[k] === false ? '' : String(fields[k]))) kept.set(k, text);
    }
    const q = kept.toString();
    if (q.length < 1500) history.replaceState(null, '', location.pathname + (q && '?' + q));
    if (fresh) sent.set('fresh', '1');
    Object.assign(tool, { busy: true, error: '', data: null });
    try {
      const r = await fetch('run', { method: 'POST', body: sent });
      const data = await r.json().catch(() => ({ error: 'The tool did not answer. Please try again.' }));
      if (data.error) tool.error = data.error; else tool.data = data;
    } catch (e) { tool.error = 'The tool could not be reached. Please try again.'; }
    tool.busy = false;
  }
  onMounted(() => { if (open || Object.keys(fields).some(k => params.has(k))) run(); });
  return tool;
}
