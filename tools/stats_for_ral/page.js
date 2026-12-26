import { computed, ref } from 'vue';
import { enwiki, num, plural, useTool } from 'kit';

const block = r => (!r.block ? 'No' : (r.block.sitewide ? 'Sitewide' : 'Partial') + (r.block.until ? '' : ', indefinite'));
const columns = [
  { id: 'user', label: 'User' }, { id: 'created', label: 'Redirects', kind: 'number' }, { id: 'queue', label: 'Not reviewed', kind: 'number' },
  { id: 'deleted', label: 'Deleted', kind: 'number' }, { id: 'last', label: 'Last one', kind: 'time' }, { id: 'block', label: 'Blocked', by: block }, { id: 'more', label: '', file: false }
];
const filters = [{ value: 'all', label: 'All users' }, { value: 'no', label: 'Not blocked' }, { value: 'yes', label: 'Blocked' }];

export default {
  setup() {
    const tool = useTool({ queue: '10', created: '100', deleted: '0' });
    const only = ref('all'), open = ref(null);
    const rows = computed(() => tool.data.rows.filter(r => only.value === 'all' || !!r.block === (only.value === 'yes')));
    const xtools = name => 'https://xtools.wmcloud.org/pages/en.wikipedia.org/' + encodeURIComponent(name) + '/0/onlyredirects';
    return { tool, only, open, rows, xtools, block, columns, filters, enwiki, num, plural };
  },
  template: `
<tool-form :tool="tool" note="This can take a minute.">
  <cdx-field><template #label>Redirects waiting for review, at least</template><cdx-text-input v-model="tool.form.queue" inputmode="numeric"/></cdx-field>
  <cdx-field><template #label>Redirects created, at least</template><cdx-text-input v-model="tool.form.created" inputmode="numeric"/></cdx-field>
  <cdx-field><template #label>Deleted redirects, at most</template><cdx-text-input v-model="tool.form.deleted" inputmode="numeric"/></cdx-field>
</tool-form>
<template v-if="tool.data">
  <div class="head"><h2>{{ plural(rows.length, 'user') }}</h2><cdx-select v-model:selected="only" :menu-items="filters" aria-label="Blocked"/></div>
  <data-table :key="only" :columns="columns" :rows="rows" file="ral" caption="Users">
    <template #user="{ item }"><a :href="enwiki('User:' + item)">{{ item }}</a></template>
    <template #block="{ row }">{{ block(row) }}</template>
    <template #more="{ row }"><cdx-button size="small" @click="open = row">Details</cdx-button></template>
  </data-table>
  <cdx-dialog v-if="open" :open="true" :title="open.user" use-close-button @update:open="open = null">
    <p><a :href="xtools(open.user)">Redirects on XTools</a></p>
    <table class="facts"><tbody>
      <tr v-if="open.block"><th>Blocked</th><td><time-ago :at="open.block.since"/> by {{ open.block.by }}<template v-if="open.block.until">, ends <time-ago :at="open.block.until"/></template><br>{{ open.block.reason }}</td></tr>
      <tr><th>First redirect</th><td><time-ago :at="open.first"/></td></tr>
      <tr><th>Last redirect</th><td><time-ago :at="open.last"/></td></tr>
      <tr><th>Last 30 days</th><td>{{ num(open.last_30) }}</td></tr>
      <tr><th>Last 90 days</th><td>{{ num(open.last_90) }}</td></tr>
      <tr><th>Active</th><td>{{ plural(open.active_days, 'day') }} in {{ plural(open.active_months, 'month') }}</td></tr>
      <tr><th>On an active day</th><td>{{ open.per_day }}</td></tr>
      <tr><th>In an active month</th><td>{{ open.per_month }}</td></tr>
      <tr><th>Busiest day</th><td>{{ open.day[0] }}, {{ num(open.day[1]) }}</td></tr>
      <tr><th>Busiest week</th><td>From {{ open.week[0] }}, {{ num(open.week[1]) }}</td></tr>
      <tr><th>Busiest month</th><td>{{ open.month[0] }}, {{ num(open.month[1]) }}</td></tr>
      <tr><th>Busiest year</th><td>{{ open.year[0] }}, {{ num(open.year[1]) }}</td></tr>
      <tr><th>Busiest 30 days</th><td>From {{ open.peak[0] }}, {{ num(open.peak[1]) }}</td></tr>
      <tr><th>Longest break</th><td>{{ plural(open.gap, 'day') }}</td></tr>
      <tr><th>Pattern</th><td>{{ open.bursts ? 'Mostly at once' : 'Spread out' }}</td></tr>
    </tbody></table>
  </cdx-dialog>
</template>`
};
