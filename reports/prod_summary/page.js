import { computed, ref } from 'vue';
import { enwiki, num, plural, useTool } from 'kit';

const columns = [
  { id: 'title', label: 'Article' }, { id: 'until', label: 'Expires', kind: 'time' }, { id: 'reason', label: 'Reason' },
  { id: 'since', label: 'Proposed', kind: 'time' }, { id: 'kind', label: 'Type' }
];

export default {
  setup() {
    const tool = useTool({}), show = ref('all');
    const expired = r => !!r.until && new Date(r.until) < Date.now();
    const some = which => tool.data.rows.filter(r => which === 'all' || expired(r) === (which === 'expired'));
    const menu = computed(() => [['all', 'All'], ['expired', 'Expired'], ['open', 'Not expired']].map(([value, label]) => ({ value, label: label + ' (' + num(some(value).length) + ')' })));
    return { tool, show, menu, expired, rows: computed(() => some(show.value)), columns, enwiki, plural };
  },
  template: `
<tool-form :tool="tool" button="Get the list"/>
<template v-if="tool.data">
  <div class="head"><h2>{{ plural(rows.length, 'article') }}</h2><cdx-select v-model:selected="show" :menu-items="menu" aria-label="Show"/></div>
  <data-table :key="show" :columns="columns" :rows="rows" caption="Articles proposed for deletion" empty="No articles found.">
    <template #title="{ item }"><a :href="enwiki(item)">{{ item }}</a></template>
    <template #until="{ row }"><cdx-info-chip v-if="expired(row)" status="error">Expired</cdx-info-chip> <time-ago :at="row.until"/></template>
  </data-table>
</template>`
};
