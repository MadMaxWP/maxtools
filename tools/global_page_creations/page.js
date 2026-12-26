import { computed, ref, watch } from 'vue';
import { plural, num, useTool } from 'kit';

const spaces = [
  ['0', 'Main'], ['1', 'Talk'], ['2', 'User'], ['3', 'User talk'], ['4', 'Project'], ['5', 'Project talk'], ['6', 'File'], ['7', 'File talk'],
  ['10', 'Template'], ['11', 'Template talk'], ['14', 'Category'], ['15', 'Category talk'], ['100', 'Portal'], ['118', 'Draft'], ['119', 'Draft talk']
];
const kinds = [{ value: 'pages', label: 'Without redirects' }, { value: 'redirects', label: 'Only redirects' }, { value: 'both', label: 'Pages and redirects' }];
const columns = [{ id: 'title', label: 'Page' }, { id: 'wiki', label: 'Project' }, { id: 'size', label: 'Bytes', kind: 'number' }, { id: 'created', label: 'Created', kind: 'time' }];

export default {
  setup() {
    const tool = useTool({ user: '', ns: ['0'], kind: 'pages', since: '', until: '', wikis: '', without: '', gone: false });
    const only = ref('all'), find = ref('');
    watch(() => tool.data, () => { only.value = 'all'; find.value = ''; });
    const wikis = computed(() => {
      const count = {};
      for (const r of tool.data.rows) count[r.wiki] = (count[r.wiki] || 0) + 1;
      return Object.entries(count).sort((a, b) => b[1] - a[1]);
    });
    const menu = computed(() => [{ value: 'all', label: 'All projects' }, ...wikis.value.map(([w, n]) => ({ value: w, label: w + ' (' + num(n) + ')' }))]);
    const rows = computed(() => { const f = find.value.trim().toLowerCase(); return tool.data.rows.filter(r => (only.value === 'all' || r.wiki === only.value) && r.title.toLowerCase().includes(f)); });
    const gone = computed(() => tool.data.rows.filter(r => r.gone).length);
    return { tool, only, find, gone, num, wikis, menu, rows, spaces, kinds, columns, plural };
  },
  template: `
<tool-form :tool="tool" note="This can take a minute for users with edits on many projects.">
  <cdx-field><template #label>Username</template><cdx-text-input v-model="tool.form.user"/></cdx-field>
  <cdx-field is-fieldset class="wide"><template #label>Namespaces</template>
    <div class="checks"><cdx-checkbox v-for="[id, name] in spaces" :key="id" v-model="tool.form.ns" :input-value="id">{{ name }}</cdx-checkbox></div>
  </cdx-field>
  <cdx-field><template #label>Pages</template><cdx-select v-model:selected="tool.form.kind" :menu-items="kinds"/></cdx-field>
  <div class="two">
    <cdx-field optional optional-flag="(optional)"><template #label>From</template><cdx-text-input v-model="tool.form.since" input-type="date"/></cdx-field>
    <cdx-field optional optional-flag="(optional)"><template #label>To</template><cdx-text-input v-model="tool.form.until" input-type="date"/></cdx-field>
  </div>
  <cdx-field optional optional-flag="(optional)"><template #label>Only on these projects</template><cdx-text-input v-model="tool.form.wikis" autocapitalize="off" spellcheck="false"/><template #help-text>Like enwiki, metawiki. Empty for all projects.</template></cdx-field>
  <cdx-field optional optional-flag="(optional)"><template #label>Not on these projects</template><cdx-text-input v-model="tool.form.without" autocapitalize="off" spellcheck="false"/></cdx-field>
  <cdx-checkbox v-model="tool.form.gone">Also deleted pages</cdx-checkbox>
</tool-form>
<template v-if="tool.data">
  <cdx-message v-if="tool.data.failed.length" type="warning">Could not check {{ tool.data.failed.join(', ') }}.</cdx-message>
  <cdx-message v-if="tool.data.cut.length" type="warning">Only the newest 50,000 are shown for {{ tool.data.cut.join(', ') }}.</cdx-message>
  <cdx-message v-if="tool.data.none.length" type="warning">The user has no edits on {{ tool.data.none.join(', ') }}.</cdx-message>
  <div class="head"><h2>{{ plural(tool.data.rows.length, 'page') }} on {{ plural(wikis.length, 'project') }}<span v-if="gone" class="small"> {{ num(gone) }} deleted</span></h2>
    <div class="row"><cdx-search-input v-model="find" placeholder="Find in titles" aria-label="Find in titles"/><cdx-select v-if="wikis.length > 1" v-model:selected="only" :menu-items="menu" :menu-config="{ visibleItemLimit: 10 }" aria-label="Project"/></div></div>
  <data-table :key="only + find" :columns="columns" :rows="rows" file="page-creations" caption="Pages created" empty="No pages found.">
    <template #title="{ row }"><a :href="row.url">{{ row.title }}</a><span v-if="row.redirect && tool.form.kind === 'both'" class="small"> redirect</span><span v-if="row.gone" class="small"> deleted</span></template>
  </data-table>
</template>`
};
