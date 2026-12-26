import { computed, ref, watch } from 'vue';
import { copy, num, page, plural, useTool, wikiUrl } from 'kit';

const names = { delete: 'To delete', revert: 'To revert', check: 'To check', reverted: 'Reverted', deleted: 'Deleted' };
const colors = { delete: 'error', revert: 'error', check: 'warning', reverted: 'success', deleted: 'success' };
const open = ['delete', 'revert', 'check'];
const wikidata = 'https://www.wikidata.org', meta = 'https://meta.wikimedia.org';
const shades = ['#6485d1', '#d97b28', '#2f9e77', '#a06bc4', '#c4a11a', '#d1495b', '#3b9ab2', '#8a8a8a', '#7a9a2e', '#b5651d'];
const time = { id: 'last', label: 'Last edit', kind: 'time' };
const pageColumns = [{ id: 'title', label: 'Page' }, { id: 'state', label: 'Status', by: r => names[r.state] }, time, { id: 'do', label: 'Action', by: r => r.url, file: false }];
const sharedColumns = [{ id: 'title', label: 'Page' }, { id: 'gap', label: 'Closest gap', kind: 'number' }, { id: 'edits', label: 'Edits in order', by: r => r.edits.length }];
const pairColumns = [
  { id: 'who', label: 'Accounts' }, { id: 'pages', label: 'Same pages', kind: 'number' },
  { id: 'page_gap', label: 'Closest on a page', kind: 'number', by: r => r.page_gap ?? 1e12 }, { id: 'any_gap', label: 'Closest anywhere', kind: 'number', by: r => r.any_gap ?? 1e12 }
];
const units = [['day', 86400], ['hour', 3600], ['minute', 60], ['second', 1]];
function gap(s) {
  if (s === null || s === undefined) return '-';
  const [unit, size] = units.find(([, n]) => s >= n) || units[3];
  return plural(Math.floor(s / size), unit);
}

export default {
  setup() {
    const tool = useTool({ users: '' });
    const tab = ref('pages'), state = ref('open'), wiki = ref('all'), user = ref('all'), find = ref(''), copied = ref('');
    watch(() => tool.data, () => { tab.value = 'pages'; state.value = 'open'; wiki.value = 'all'; user.value = 'all'; find.value = ''; });

    // stewards can act everywhere, global sysops not where the wiki opted out
    const can = w => page.data.groups.includes('steward') || (page.data.groups.includes('global-sysop') && !tool.data.local.includes(w));
    const index = (w, q) => tool.data.urls[w] + '/w/index.php?' + new URLSearchParams(q);
    const at = r => (r.id ? index(r.wiki, { curid: r.id }) : index(r.wiki, { title: 'Special:Log', page: r.title }));
    function actions(r) {
      if (!r.id) return [['Log', at(r)]];
      const list = [];
      if (r.state === 'delete' && can(r.wiki)) list.push(['Delete', index(r.wiki, { curid: r.id, action: 'delete' })]);
      if (r.diff.length && r.diff[0]) list.push(['Diff', index(r.wiki, { oldid: r.diff[0], diff: r.diff[1] })]);
      list.push(['History', index(r.wiki, { curid: r.id, action: 'history' })]);
      if (r.state === 'delete' && !can(r.wiki)) {
        list.push(tool.data.local.includes(r.wiki) ? ['Local admins', index(r.wiki, { title: 'Special:ListUsers', group: 'sysop' })] : ['Ask on Meta', wikiUrl(meta, 'Steward requests/Miscellaneous')]);
      }
      return list;
    }
    const count = s => tool.data.pages.filter(p => p.state === s).length;
    const states = computed(() => [
      { value: 'open', label: 'Needs action (' + num(open.reduce((n, s) => n + count(s), 0)) + ')' }, ...Object.keys(names).map(s => ({ value: s, label: names[s] + ' (' + num(count(s)) + ')' })),
      { value: 'all', label: 'All (' + num(tool.data.pages.length) + ')' }
    ]);
    const wikis = computed(() => {
      const n = {};
      for (const p of tool.data.pages) if (open.includes(p.state)) n[p.wiki] = (n[p.wiki] || 0) + 1;
      const all = [...new Set(tool.data.pages.map(p => p.wiki))].sort((a, b) => (n[b] || 0) - (n[a] || 0) || (a < b ? -1 : 1));
      return [{ value: 'all', label: 'All projects' }, ...all.map(w => ({ value: w, label: w + (n[w] ? ' (' + num(n[w]) + ')' : '') }))];
    });
    const people = computed(() => [{ value: 'all', label: 'All accounts' }, ...tool.data.users.map(u => ({ value: u.user, label: u.user }))]);
    const rows = computed(() => {
      const f = find.value.trim().toLowerCase();
      return tool.data.pages.filter(p => (state.value === 'all' || (state.value === 'open' ? open.includes(p.state) : p.state === state.value)) && (wiki.value === 'all' || p.wiki === wiki.value)
        && (user.value === 'all' || p.users[user.value]) && (p.title.toLowerCase().includes(f) || label(p).toLowerCase().includes(f))).map(p => ({ ...p, url: at(p) }));
    });
    const labels = computed(() => Object.fromEntries(tool.data.items.map(i => [i.id, i.label])));
    const label = p => (p.wiki === 'wikidatawiki' && labels.value[p.title]) || '';
    const list = async () => {
      copied.value = await copy(rows.value.map(r => '* [' + r.url + ' ' + r.title.replace(/[[\]]/g, '') + '] (' + r.wiki + ') – ' + names[r.state].toLowerCase()).join('\n')) ? 'Copied' : 'Could not copy';
      setTimeout(() => { copied.value = ''; }, 2000);
    };
    const add = name => { tool.form.users = tool.form.users.trim() + '\n' + name; scrollTo(0, 0); };
    const central = name => wikiUrl(meta, 'Special:CentralAuth/' + name);
    const hours = computed(() => Object.entries(tool.data.compare.hours).map(([name, data], i) => ({ label: name, data, backgroundColor: shades[i] })));
    const clock = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
    // time since the edit before, when that one is by somebody else
    const steps = r => r.edits.map((e, i) => ({ ...e, after: i && r.edits[i - 1].user !== e.user ? gap((new Date(e.at) - new Date(r.edits[i - 1].at)) / 1000) : '' }));
    const pairs = computed(() => tool.data.compare.pairs.map(p => ({ ...p, who: p.a + ' and ' + p.b })));
    const checked = name => tool.data.users.some(u => u.user === name);
    return {
      tool, tab, state, wiki, user, find, copied, states, wikis, people, rows, list, label, actions, at, names, colors, num, plural, gap, steps, pairs, add, central, checked, hours, clock,
      wikidata, wikiUrl, pageColumns, sharedColumns, pairColumns
    };
  },
  template: `
<tool-form :tool="tool" button="Check" note="This can take a minute for accounts with edits on many projects.">
  <cdx-field><template #label>Accounts</template><cdx-text-area v-model="tool.form.users" :rows="4" spellcheck="false" autocapitalize="off"/><template #help-text>One on each line, up to 10. Temporary accounts work too. Accounts with 5,000 or more edits are skipped.</template></cdx-field>
</tool-form>
<template v-if="tool.data">
  <cdx-message v-for="s in tool.data.skipped" :key="s.user" type="warning">{{ s.user }} was skipped: {{ s.why }}.</cdx-message>
  <cdx-message v-if="tool.data.failed.length" type="warning">Could not check {{ tool.data.failed.join(', ') }}.</cdx-message>
  <cdx-tabs v-model:active="tab" class="tabs">
    <cdx-tab name="pages" label="Pages">
      <p class="small">Good edits are listed too, look before you act.</p>
      <div class="filters">
        <cdx-select v-model:selected="state" :menu-items="states" aria-label="Status"/>
        <cdx-select v-if="wikis.length > 2" v-model:selected="wiki" :menu-items="wikis" :menu-config="{ visibleItemLimit: 10 }" aria-label="Project"/>
        <cdx-select v-if="people.length > 2" v-model:selected="user" :menu-items="people" aria-label="Account"/>
        <cdx-search-input v-model="find" placeholder="Find in titles" aria-label="Find in titles"/>
        <cdx-button v-if="rows.length" @click="list">{{ copied || 'Copy list' }}</cdx-button>
      </div>
      <data-table class="tight" :columns="pageColumns" :rows="rows" file="swmt-cleanup" caption="Pages" :empty="state === 'open' ? 'Nothing left to do.' : 'Nothing found.'">
        <template #title="{ row }"><a :href="row.url">{{ label(row) || row.title }}</a><div class="tiny">{{ row.wiki }}<template v-if="label(row)">, {{ row.title }}</template>, {{ plural(row.edits, 'edit') }}<template v-if="tool.data.users.length > 1"> by {{ Object.keys(row.users).join(', ') }}</template></div></template>
        <template #state="{ item }"><cdx-info-chip :status="colors[item]">{{ names[item] }}</cdx-info-chip></template>
        <template #do="{ row }"><span class="links"><a v-for="[name, url] in actions(row)" :key="name" :href="url" target="_blank" rel="noopener">{{ name }}</a></span></template>
      </data-table>
    </cdx-tab>

    <cdx-tab name="items" label="Wikidata">
      <p class="small">Items they edited, and items of pages they made. Names in bold are the accounts you are checking.</p>
      <cdx-message v-if="tool.data.more_items" type="warning">{{ plural(tool.data.more_items, 'older item') }} not shown.</cdx-message>
      <template v-if="tool.data.others.length">
        <h2>Others who made pages for the same items</h2>
        <ul class="plain"><li v-for="o in tool.data.others.slice(0, 20)" :key="o.user"><a :href="central(o.user)">{{ o.user }}</a> <span class="small">{{ plural(o.items.length, 'item') }}</span> <button type="button" class="aslink small" @click="add(o.user)">Add to the form</button></li></ul>
      </template>
      <p v-if="!tool.data.items.length" class="empty">No items found.</p>
      <section v-for="i in tool.data.items" :key="i.id" class="item">
        <h3><a :href="wikiUrl(wikidata, i.id)">{{ i.label || i.id }}</a> <span v-if="i.label" class="small">{{ i.id }}</span> <cdx-info-chip v-if="i.state" :status="colors[i.state]">{{ names[i.state] }}</cdx-info-chip></h3>
        <div class="charts">
          <div><h4>{{ plural(i.total, 'linked page') }}</h4>
            <ul class="plain"><li v-for="l in i.links" :key="l.wiki"><span class="small">{{ l.wiki }}</span> <a :href="l.url">{{ l.title }}</a><div v-if="l.by" class="tiny">made by <b v-if="checked(l.by)">{{ l.by }}</b><template v-else>{{ l.by }}</template><template v-if="l.at">, <time-ago :at="l.at"/></template></div></li></ul>
            <p v-if="i.total > i.links.length" class="small">{{ i.links.length ? plural(i.total - i.links.length, 'more page') + ' by others.' : 'Too many pages to look up who made them.' }}</p></div>
          <div v-if="i.did.length"><h4>Edits on the item</h4>
            <ul class="plain"><li v-for="d in i.did.slice(0, 10)" :key="d.id"><a :href="wikiUrl(wikidata, 'Special:Diff/' + d.id)">{{ d.what }}</a> {{ d.wiki }} {{ d.text }}<div class="tiny"><b>{{ d.user }}</b>, <time-ago :at="d.at"/><template v-if="d.reverted">, reverted</template><template v-else-if="d.gone">, link is gone</template></div></li></ul>
            <p v-if="i.did.length > 10" class="small">{{ plural(i.did.length - 10, 'more edit') }}</p></div>
        </div>
      </section>
    </cdx-tab>

    <cdx-tab v-if="tool.data.compare" name="compare" label="Compare">
      <data-table class="tight" :columns="pairColumns" :rows="pairs" caption="Accounts">
        <template #who="{ row }">{{ row.who }}<div class="tiny">{{ plural(row.wikis, 'same project') }}, {{ plural(row.items, 'same item') }}</div></template>
        <template #page_gap="{ row }">{{ gap(row.page_gap) }}</template>
        <template #any_gap="{ row }">{{ gap(row.any_gap) }}</template>
      </data-table>
      <h2>Hours of the day, UTC</h2>
      <chart-box type="bar" :labels="clock" :sets="hours" label="Edits in each hour"/>
      <h2>Same pages</h2>
      <data-table class="tight" :columns="sharedColumns" :rows="tool.data.compare.pages" caption="Same pages" empty="They have not edited the same pages.">
        <template #title="{ row }"><a :href="at(row)">{{ label(row) || row.title }}</a><div class="tiny">{{ row.wiki }}</div><cdx-info-chip :status="colors[row.state]">{{ names[row.state] }}</cdx-info-chip></template>
        <template #gap="{ item }">{{ gap(item) }}</template>
        <template #edits="{ row }"><details><summary>{{ plural(row.edits.length, 'edit') }} by {{ plural(row.users.length, 'account') }}</summary><div v-for="e in steps(row)" :key="e.id">{{ e.user }}, <time-ago :at="e.at"/><template v-if="e.after">, {{ e.after }} later</template></div></details></template>
      </data-table>
    </cdx-tab>

    <cdx-tab name="users" label="Accounts">
      <section v-for="u in tool.data.users" :key="u.user" class="item">
        <h3><a :href="central(u.user)">{{ u.user }}</a> <cdx-info-chip v-if="u.locked" status="error">Locked</cdx-info-chip></h3>
        <table class="facts"><tbody>
          <tr><th>Edits</th><td>{{ num(u.edits) }} on {{ plural(u.wikis, 'project') }}</td></tr>
          <tr><th>Registered</th><td><time-ago :at="u.registered"/></td></tr>
          <tr><th>Home</th><td>{{ u.home || '-' }}</td></tr>
          <tr v-if="u.groups.length"><th>Global groups</th><td>{{ u.groups.join(', ') }}</td></tr>
          <tr><th>Blocked on</th><td>{{ u.blocked.join(', ') || '-' }}</td></tr>
        </tbody></table>
      </section>
    </cdx-tab>
  </cdx-tabs>
</template>`
};
