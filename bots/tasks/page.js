import { ref } from 'vue';
import { enwiki, useTool } from 'kit';

const columns = [
  { id: 'job', label: 'Job' }, { id: 'status', label: 'Status' }, { id: 'last', label: 'Last run', kind: 'time' }, { id: 'next', label: 'Next run', kind: 'time' }
];
const color = s => (/fail|error|unable|not running/i.test(s) ? 'danger' : /running|active|success|complete|ok/i.test(s) ? 'success' : /warn|stale/i.test(s) ? 'warning' : 'default');

export default {
  setup() {
    const find = ref('');
    const some = jobs => jobs.filter(j => (j.job + ' ' + j.status + ' ' + j.type).toLowerCase().includes(find.value.trim().toLowerCase()));
    return { tool: useTool({}, { open: true }), find, some, columns, color, enwiki };
  },
  template: `
<loading-circle v-if="tool.busy"/>
<div v-if="tool.error" class="alert alert-danger" role="alert">{{ tool.error }}</div>
<template v-if="tool.data">
  <input v-model="find" type="search" class="form-control find" placeholder="Find a job" aria-label="Find a job">
  <section v-for="b in tool.data.bots" :key="b.tool">
    <h2><a :href="enwiki('User:' + b.name)">{{ b.name }}</a> <span class="small">{{ b.tool }}<template v-if="b.jobs.length">, checked <time-ago :at="b.jobs[0].updated"/></template></span></h2>
    <data-table class="tight" :columns="columns" :rows="some(b.jobs)" :caption="b.name" empty="No jobs found.">
      <template #job="{ row }">{{ row.job }}<div class="tiny">{{ row.type }} <code>{{ row.schedule }}</code></div></template>
      <template #status="{ item }"><span v-if="item" class="label" :class="'label-' + color(item)">{{ item }}</span></template>
    </data-table>
  </section>
</template>`
};
