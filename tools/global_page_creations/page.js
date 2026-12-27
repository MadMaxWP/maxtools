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
  <form-field label="Username"><input v-model="tool.form.user" type="text" class="form-control"></form-field>
  <fieldset class="form-group"><legend>Namespaces</legend>
    <div class="checks"><label v-for="[id, name] in spaces" :key="id" class="checkbox-inline"><input v-model="tool.form.ns" type="checkbox" :value="id"> {{ name }}</label></div>
  </fieldset>
  <form-field label="Pages"><select-box v-model="tool.form.kind" :items="kinds"/></form-field>
  <div class="two">
    <form-field label="From" optional><input v-model="tool.form.since" type="date" class="form-control"></form-field>
    <form-field label="To" optional><input v-model="tool.form.until" type="date" class="form-control"></form-field>
  </div>
  <form-field label="Only on these projects" optional help="Like enwiki, metawiki. Empty for all projects."><input v-model="tool.form.wikis" type="text" class="form-control" autocapitalize="off" spellcheck="false"></form-field>
  <form-field label="Not on these projects" optional><input v-model="tool.form.without" type="text" class="form-control" autocapitalize="off" spellcheck="false"></form-field>
  <div class="checkbox"><label><input v-model="tool.form.gone" type="checkbox"> Also deleted pages</label></div>
</tool-form>
<template v-if="tool.data">
  <div v-if="tool.data.failed.length" class="alert alert-warning">Could not check {{ tool.data.failed.join(', ') }}.</div>
  <div v-if="tool.data.cut.length" class="alert alert-warning">Only the newest 50,000 are shown for {{ tool.data.cut.join(', ') }}.</div>
  <div v-if="tool.data.none.length" class="alert alert-warning">The user has no edits on {{ tool.data.none.join(', ') }}.</div>
  <div class="head"><h2>{{ plural(tool.data.rows.length, 'page') }} on {{ plural(wikis.length, 'project') }}<span v-if="gone" class="small"> {{ num(gone) }} deleted</span></h2>
    <div class="filters"><input v-model="find" type="search" class="form-control" placeholder="Find in titles" aria-label="Find in titles"><select-box v-if="wikis.length > 1" v-model="only" :items="menu" label="Project"/></div></div>
  <data-table :key="only + find" :columns="columns" :rows="rows" file="page-creations" caption="Pages created" empty="No pages found.">
    <template #title="{ row }"><a :href="row.url">{{ row.title }}</a><span v-if="row.redirect && tool.form.kind === 'both'" class="small"> redirect</span><span v-if="row.gone" class="small"> deleted</span></template>
  </data-table>
</template>`
};
