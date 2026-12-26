import { computed, ref, watch } from 'vue';
import { copy, num, useTool, wikiUrl } from 'kit';

const undo = '#6485d1', rollback = '#d97b29';
const pie = [undo, rollback, '#2f9e77', '#9f6bc2', '#c2a11d', '#c95b7c', '#8f959c'];
const kinds = [['undo', 'mw-undo'], ['rollback', 'mw-rollback']];
const number = (id, label) => ({ id, label, kind: 'number' });
const wikiColumns = [{ id: 'wiki', label: 'Project' }, number('total', 'Total'), number('undo', 'Undo'), number('rollback', 'Rollback'), number('month', 'Last 30 days')];
const sumColumns = [{ id: 'when', label: 'When' }, number('undo', 'Undo'), number('rollback', 'Rollback'), number('total', 'Total')];
const boardColumns = [{ id: 'title', label: 'Page' }, number('count', 'Edits')];

// rows are [wiki, month, undos, rollbacks]
function group(rows, key) {
  const out = new Map();
  for (const r of rows) {
    const k = key(r);
    if (!out.has(k)) out.set(k, { key: k, undo: 0, rollback: 0, total: 0, rows: new Map() });
    const g = out.get(k), w = g.rows.get(r[0]) || { wiki: r[0], undo: 0, rollback: 0 };
    g.undo += r[2]; g.rollback += r[3]; g.total += r[2] + r[3];
    w.undo += r[2]; w.rollback += r[3];
    g.rows.set(r[0], w);
  }
  return [...out.values()].map(g => ({ ...g, rows: [...g.rows.values()] }));
}

export default {
  setup() {
    const tool = useTool({ user: '', wikis: '', token: '' });
    // the token opens an old saved result
    watch(() => [tool.form.user, tool.form.wikis], () => { tool.form.token = ''; });
    watch(() => tool.data, d => { if (d && tool.form.token) tool.form.user = d.user; });
    const all = computed(() => group(tool.data.rows, () => '')[0]);
    const wikis = computed(() => group(tool.data.rows, r => r[0]).map(g => ({ ...g, wiki: g.key, month: monthOf(g.key) })).sort((a, b) => b.total - a.total));
    const monthOf = w => { const r = (tool.data.recent || {})[w], i = 2 * (tool.data.last || []).indexOf(30); return r ? r[i] + r[i + 1] : 0; };
    const summary = computed(() => [...tool.data.last.map((n, i) => {
      const add = k => Object.values(tool.data.recent).reduce((sum, r) => sum + r[2 * i + k], 0);
      return { when: n === 365 ? 'Last year' : 'Last ' + n + ' days', undo: add(0), rollback: add(1), total: add(0) + add(1) };
    }), { when: 'All time', undo: all.value.undo, rollback: all.value.rollback, total: all.value.total }]);
    const best = computed(() => periods.value[0][2].reduce((a, b) => (b.total > a.total ? b : a)));
    const time = key => group(tool.data.rows.filter(r => r[1]), key).sort((a, b) => (a.key < b.key ? -1 : 1));
    const periods = computed(() => [['Months', 'Month', time(r => r[1])], ['Years', 'Year', time(r => r[1].slice(0, 4))]]);
    const top = computed(() => {
      const list = wikis.value.slice(0, 6).map(w => [w.wiki, w.total]), rest = wikis.value.slice(6).reduce((n, w) => n + w.total, 0);
      return rest ? [...list, ['Others', rest]] : list;
    });
    const bars = list => [{ label: 'Undo', data: list.map(p => p.undo), backgroundColor: undo }, { label: 'Rollback', data: list.map(p => p.rollback), backgroundColor: rollback }];
    function edits(wiki, tag, period = '') {
      const url = tool.data.urls[wiki];
      const end = period.length === 4 ? period + '-12-31' : period && period + '-' + new Date(period.slice(0, 4), period.slice(5), 0).getDate();
      return wikiUrl(url, 'Special:Contributions/' + tool.data.user) + '?' + new URLSearchParams({ tagfilter: tag, ...(period && { start: period.length === 4 ? period + '-01-01' : period + '-01', end }) });
    }
    const board = r => 'https://sigma.toolforge.org/usersearch.py?' + new URLSearchParams({ name: tool.data.user, page: r.title, max: 500, server: r.wiki });
    const copied = ref('');
    const share = async () => { copied.value = await copy(location.href) ? 'Copied' : 'Copy it from the address bar'; setTimeout(() => { copied.value = ''; }, 2000); };
    const columns = label => [{ id: 'key', label }, number('undo', 'Undo'), number('rollback', 'Rollback'), number('total', 'Total')];
    return { tool, all, summary, best, sumColumns, wikis, periods, top, bars, edits, share, copied, columns, num, board, wikiUrl, pie, kinds, undo, rollback, wikiColumns, boardColumns };
  },
  template: `
<tool-form :tool="tool" recent note="This can take a minute for users with edits on many projects.">
  <cdx-field><template #label>Username</template><cdx-text-input v-model="tool.form.user"/></cdx-field>
  <cdx-field optional optional-flag="(optional)"><template #label>Only on these projects</template><cdx-text-input v-model="tool.form.wikis" autocapitalize="off" spellcheck="false"/><template #help-text>Like enwiki, metawiki. Empty for all projects.</template></cdx-field>
</tool-form>
<template v-if="tool.data">
  <cdx-message v-if="tool.data.failed.length" type="warning">Could not check {{ tool.data.failed.join(', ') }}.</cdx-message>
  <cdx-message v-if="tool.data.none?.length" type="warning">{{ tool.data.user }} has no edits on {{ tool.data.none.join(', ') }}.</cdx-message>
  <div class="head"><h2><a :href="wikiUrl('https://meta.wikimedia.org', 'Special:CentralAuth/' + tool.data.user)">{{ tool.data.user }}</a></h2>
    <cdx-button @click="share">{{ copied || 'Copy link' }}</cdx-button></div>
  <p v-if="!all" class="empty">No undos or rollbacks found.</p>
  <template v-else>
    <div v-if="tool.data.last" class="charts">
      <data-table :columns="sumColumns" :rows="summary" caption="Summary"/>
      <table class="facts"><tbody>
        <tr><th>First one</th><td><time-ago :at="tool.data.first"/></td></tr>
        <tr><th>Latest one</th><td><time-ago :at="tool.data.latest"/></td></tr>
        <tr><th>Busiest month</th><td>{{ best.key }}, {{ num(best.total) }}</td></tr>
        <tr><th>Most on</th><td>{{ wikis[0].wiki }}, {{ Math.round(wikis[0].total / all.total * 100) }}% of all</td></tr>
      </tbody></table>
    </div>
    <div class="charts">
      <section><h3>Undo and rollback</h3><chart-box type="pie" :labels="['Undo', 'Rollback']" :sets="[{ data: [all.undo, all.rollback], backgroundColor: [undo, rollback] }]" label="Undos and rollbacks"/></section>
      <section v-if="wikis.length > 1"><h3>On each project</h3><chart-box type="pie" :labels="top.map(x => x[0])" :sets="[{ data: top.map(x => x[1]), backgroundColor: pie }]" label="Projects"/></section>
      <section v-for="[name, , list] in periods.slice().reverse()" :key="name"><h3>{{ name }}</h3><chart-box type="bar" :labels="list.map(p => p.key)" :sets="bars(list)" :label="name"/></section>
    </div>
    <h2>Projects</h2>
    <data-table :columns="tool.data.last ? wikiColumns : wikiColumns.slice(0, 4)" :rows="wikis" file="undos-and-rollbacks" caption="Projects">
      <template #wiki="{ item }"><a :href="tool.data.urls[item]">{{ item }}</a></template>
      <template v-for="[kind, tag] in kinds" :key="kind" #[kind]="{ row }"><a v-if="row[kind]" :href="edits(row.wiki, tag)">{{ num(row[kind]) }}</a><template v-else>0</template></template>
    </data-table>
    <template v-for="[name, label, list] in periods" :key="name">
      <h2>{{ name }}</h2>
      <data-table :columns="columns(label)" :rows="list.slice().reverse()" :caption="name">
        <template v-for="[kind, tag] in kinds" :key="kind" #[kind]="{ row }">
          <a v-if="row[kind] && row.rows.filter(w => w[kind]).length === 1" :href="edits(row.rows.find(w => w[kind]).wiki, tag, row.key)">{{ num(row[kind]) }}</a>
          <details v-else-if="row[kind]"><summary>{{ num(row[kind]) }}</summary><div v-for="w in row.rows.filter(w => w[kind])" :key="w.wiki"><a :href="edits(w.wiki, tag, row.key)">{{ w.wiki }}</a> {{ num(w[kind]) }}</div></details>
          <template v-else>0</template>
        </template>
      </data-table>
    </template>
  </template>
  <template v-if="tool.data.reports.length">
    <h2>Edits on noticeboards</h2>
    <data-table :columns="boardColumns" :rows="tool.data.reports" caption="Edits on noticeboards">
      <template #count="{ row }"><a v-if="row.count" :href="board(row)">{{ num(row.count) }}</a><template v-else>0</template></template>
    </data-table>
  </template>
</template>`
};
