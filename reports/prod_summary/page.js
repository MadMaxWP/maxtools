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
    const some = which => tool.data.rows.filter(r => which === 'all' || (which === 'expired' ? expired(r) : which === 'open' ? !expired(r) : r.kind === which));
    const menu = computed(() => [
      ['all', 'All'], ['expired', 'Expired'], ['open', 'Not expired'], ...[...new Set(tool.data.rows.map(r => r.kind))].sort().map(k => [k, k])
    ].map(([value, label]) => ({ value, label: label + ' (' + num(some(value).length) + ')' })));
    return { tool, show, menu, expired, rows: computed(() => some(show.value)), columns, enwiki, plural };
  },
  template: `
<tool-form :tool="tool" button="Get the list"/>
<template v-if="tool.data">
  <div class="head"><h2>{{ plural(rows.length, 'article') }}</h2><cdx-select v-model:selected="show" :menu-items="menu" aria-label="Show"/></div>
  <data-table :key="show" class="tight" :columns="columns" :rows="rows" file="prods" caption="Articles proposed for deletion" empty="No articles found.">
    <template #title="{ row }"><a :href="enwiki(row.title)">{{ row.title }}</a><div v-if="row.short" class="tiny">{{ row.short }}</div></template>
    <template #until="{ row }"><cdx-info-chip v-if="expired(row)" status="error">Expired</cdx-info-chip> <time-ago :at="row.until"/></template>
    <template #reason="{ row }">
      <template v-for="([words, url], i) in row.parts" :key="i"><a v-if="url" :href="url">{{ words }}</a><template v-else>{{ words }}</template></template>
      <div v-if="row.by" class="tiny">by <a :href="enwiki('User:' + row.by)">{{ row.by }}</a></div>
    </template>
    <template #kind="{ row }">{{ row.kind }}<div v-if="row.tags > 1" class="tiny">{{ row.tags }} tags</div></template>
  </data-table>
  <template v-if="tool.data.odd.length"><h2>In the category without a tag</h2><ul class="plain"><li v-for="t in tool.data.odd" :key="t"><a :href="enwiki(t)">{{ t }}</a></li></ul></template>
</template>`
};
