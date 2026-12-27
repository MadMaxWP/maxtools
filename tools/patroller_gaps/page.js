import { computed, ref } from 'vue';
import { copy, enwiki, num, plural, useTool } from 'kit';

const steps = [5, 10, 20, 30, 40, 50, 60];
const columns = [{ id: 'title', label: 'Article' }, { id: 'time', label: 'Reviewed', kind: 'time' }, { id: 'gap', label: 'Gap in seconds', kind: 'number' }];

export default {
  setup() {
    const tool = useTool({ user: '', days: '' });
    const under = ref('60'), copied = ref('');
    const menu = computed(() => steps.map(n => ({ value: String(n), label: 'Under ' + n + ' seconds (' + num(tool.data.rows.filter(r => r.gap < n).length) + ')' })));
    const rows = computed(() => tool.data.rows.filter(r => r.gap < under.value));
    async function wikitable() {
      const out = ['{| class="wikitable sortable"', '! Date !! Time (UTC) !! Article !! Gap in seconds'];
      for (const r of rows.value) out.push('|-', `| ${r.time.slice(0, 10)} || ${r.time.slice(11, 19)} || [[${r.title}]] || ${r.gap}`);
      copied.value = await copy([...out, '|}'].join('\n')) ? 'Copied' : 'Your browser did not allow it';
      setTimeout(() => { copied.value = ''; }, 2000);
    }
    return { tool, under, copied, menu, rows, columns, enwiki, plural, wikitable };
  },
  template: `
<tool-form :tool="tool">
  <form-field label="Patroller"><input v-model="tool.form.user" type="text" class="form-control"></form-field>
  <form-field label="Last days" optional help="Empty for all time."><input v-model="tool.form.days" type="text" class="form-control" inputmode="numeric"></form-field>
</tool-form>
<template v-if="tool.data">
  <div v-if="tool.data.cut" class="alert alert-warning">Only the first 10,000 reviews were checked. Set the days to see newer ones.</div>
  <div class="head"><h2>{{ plural(tool.data.reviews, 'review') }} checked</h2>
    <div class="filters"><select-box v-model="under" :items="menu" label="Gap"/><button v-if="rows.length" type="button" class="btn btn-default" @click="wikitable">{{ copied || 'Copy as wikitable' }}</button></div></div>
  <data-table :key="under" :columns="columns" :rows="rows" caption="Reviews" empty="No reviews found.">
    <template #title="{ item }"><a :href="enwiki(item)">{{ item }}</a></template>
  </data-table>
</template>`
};
