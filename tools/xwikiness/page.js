import { num, plural, useTool } from 'kit';

const columns = [{ id: 'wiki', label: 'Project' }, { id: 'edits', label: 'Edits', kind: 'number' }];
const options = { scales: { y: { type: 'logarithmic', min: 1 }, x: { ticks: { maxRotation: 0, autoSkipPadding: 12 } } } };

export default {
  setup: () => ({ tool: useTool({ user: '' }), columns, options, num, plural }),
  template: `
<tool-form :tool="tool">
  <form-field label="Username"><input v-model="tool.form.user" type="text" class="form-control"></form-field>
</tool-form>
<template v-if="tool.data">
  <table class="table facts"><tbody>
    <tr><th>Edits</th><td>{{ num(tool.data.total) }} on {{ plural(tool.data.wikis.length, 'project') }}</td></tr>
    <tr><th>Average</th><td>{{ num(tool.data.average) }} on each project</td></tr>
    <tr><th>Most edits on</th><td>{{ tool.data.wikis[0].wiki }}, {{ Math.round(tool.data.wikis[0].edits / tool.data.total * 100) }}% of all</td></tr>
    <tr><th>Theil index</th><td>{{ tool.data.theil }} <span class="small">0 is even, 1 is all on one project</span></td></tr>
  </tbody></table>
  <h2>Projects with more than</h2>
  <table class="table facts"><tbody><tr v-for="[n, wikis] in tool.data.above" :key="n"><th>{{ plural(n, 'edit') }}</th><td>{{ num(wikis) }}</td></tr></tbody></table>
  <h2>Edits on each project</h2>
  <chart-box type="line" :labels="tool.data.wikis.map(w => w.wiki)" :sets="[{ label: 'Edits', data: tool.data.wikis.map(w => w.edits), borderColor: '#6485d1', backgroundColor: '#6485d1', borderWidth: 2 }]" :options="options" label="Edits on each project"/>
  <data-table :columns="columns" :rows="tool.data.wikis" file="xwikiness" caption="Edits on each project"><template #wiki="{ row }"><a :href="row.url">{{ row.wiki }}</a></template></data-table>
</template>`
};
