import { useTool } from 'kit';

const rows = [
  ['Type', 'type'], ['Provider', 'provider'], ['Organisation', 'organisation'], ['ASN', 'asn'], ['Range', 'range'],
  ['Country', 'country'], ['Region', 'region'], ['City', 'city'], ['Timezone', 'timezone']
];

export default {
  setup: () => ({ tool: useTool({ ip: '' }), rows }),
  template: `
<tool-form :tool="tool" button="Check">
  <form-field label="IP"><input v-model="tool.form.ip" type="text" class="form-control" autocapitalize="off" autocomplete="off" spellcheck="false"></form-field>
</tool-form>
<template v-if="tool.data">
  <h2 class="mono">{{ tool.data.ip }}</h2>
  <p class="chips">
    <span class="label" :class="'label-' + (tool.data.proxy === 'yes' ? 'danger' : 'success')">{{ tool.data.proxy !== 'yes' ? 'Not a proxy' : tool.data.type === 'VPN' ? 'VPN' : 'Proxy' }}</span>
    <span v-if="tool.data.blocks.length" class="label label-danger">Globally blocked</span>
  </p>
  <table class="table facts"><tbody>
    <tr v-for="[label, key] in rows" :key="key"><th>{{ label }}</th><td>{{ tool.data[key] || '-' }}</td></tr>
    <tr v-for="b in tool.data.blocks" :key="b.target"><th>Global block</th><td>
      <span class="mono">{{ b.target }}</span> by {{ b.by }}, {{ b.expiry === 'infinity' ? 'never ends' : 'ends ' }}<time-ago v-if="b.expiry !== 'infinity'" :at="b.expiry"/><br>{{ b.reason }}
    </td></tr>
  </tbody></table>
</template>`
};
