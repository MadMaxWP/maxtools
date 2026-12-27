import { useTool } from 'kit';

export default {
  setup: () => ({ tool: useTool({ ips: '' }) }),
  template: `
<tool-form :tool="tool" button="Calculate">
  <form-field label="IPs, one on each line"><textarea v-model="tool.form.ips" rows="7" class="form-control" spellcheck="false"></textarea></form-field>
</tool-form>
<template v-if="tool.data">
  <p class="answer mono">{{ tool.data.range }}</p>
  <div v-if="tool.data.too_big" class="alert alert-warning">This range is too big to block. Try a few smaller ones.</div>
</template>`
};
