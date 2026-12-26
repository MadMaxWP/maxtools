import { useTool } from 'kit';

export default {
  setup: () => ({ tool: useTool({ ips: '' }) }),
  template: `
<tool-form :tool="tool" button="Calculate">
  <cdx-field><template #label>IPs, one on each line</template><cdx-text-area v-model="tool.form.ips" rows="7" spellcheck="false"/></cdx-field>
</tool-form>
<template v-if="tool.data">
  <p class="answer mono">{{ tool.data.range }}</p>
  <cdx-message v-if="tool.data.too_big" type="warning">This range is too big to block. Try a few smaller ones.</cdx-message>
</template>`
};
