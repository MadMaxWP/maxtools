import { watch } from 'vue';
import { useTool } from 'kit';

const types = [{ value: '4', label: 'IPv4' }, { value: '6', label: 'IPv6' }];
const examples = { 4: 'Like 192.0.2.1 and 192.0.2.200.', 6: 'Like 2001:db8::1 and 2001:db8::2.' };

export default {
  setup() {
    const tool = useTool({ type: '4', ips: '' });
    // follow what was pasted
    watch(() => tool.form.ips, ips => { if (ips.includes(':')) tool.form.type = '6'; else if (ips.includes('.')) tool.form.type = '4'; }, { immediate: true });
    return { tool, types, examples };
  },
  template: `
<tool-form :tool="tool" button="Calculate">
  <form-field label="Type"><select-box v-model="tool.form.type" :items="types"/></form-field>
  <form-field label="IPs, one on each line" :help="examples[tool.form.type]"><textarea v-model="tool.form.ips" rows="7" class="form-control" spellcheck="false"></textarea></form-field>
</tool-form>
<template v-if="tool.data">
  <p class="answer mono">{{ tool.data.range }}</p>
  <div v-if="tool.data.too_big" class="alert alert-warning">This range is too big to block. Try a few smaller ones.</div>
</template>`
};
