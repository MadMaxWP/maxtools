import { useTool } from 'kit';

const rows = [
  ['Type', 'type'], ['Provider', 'provider'], ['Organisation', 'organisation'], ['ASN', 'asn'], ['Range', 'range'],
  ['Country', 'country'], ['Region', 'region'], ['City', 'city'], ['Timezone', 'timezone']
];

export default {
  setup: () => ({ tool: useTool({ ip: '' }), rows }),
  template: `
<tool-form :tool="tool" button="Check">
  <cdx-field><template #label>IP</template><cdx-text-input v-model="tool.form.ip" autocapitalize="off" autocomplete="off" spellcheck="false"/></cdx-field>
</tool-form>
<template v-if="tool.data">
  <h2 class="mono">{{ tool.data.ip }}</h2>
  <p class="chips">
    <cdx-info-chip :status="tool.data.proxy === 'yes' ? 'error' : 'success'">{{ tool.data.proxy !== 'yes' ? 'Not a proxy' : tool.data.type === 'VPN' ? 'VPN' : 'Proxy' }}</cdx-info-chip>
    <cdx-info-chip v-if="tool.data.blocks.length" status="error">Globally blocked</cdx-info-chip>
  </p>
  <table class="facts"><tbody>
    <tr v-for="[label, key] in rows" :key="key"><th>{{ label }}</th><td>{{ tool.data[key] || '-' }}</td></tr>
    <tr v-for="b in tool.data.blocks" :key="b.target"><th>Global block</th><td>
      <span class="mono">{{ b.target }}</span> by {{ b.by }}, {{ b.expiry === 'infinity' ? 'never ends' : 'ends ' }}<time-ago v-if="b.expiry !== 'infinity'" :at="b.expiry"/><br>{{ b.reason }}
    </td></tr>
  </tbody></table>
</template>`
};
