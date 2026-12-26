export const ToolForm = {
  props: { tool: Object, button: { type: String, default: 'Search' }, note: String },
  template: `
<form class="form" @submit.prevent="tool.run()">
  <slot/>
  <div class="row"><cdx-button type="submit" action="progressive" weight="primary" :disabled="tool.busy">{{ button }}</cdx-button></div>
</form>
<template v-if="tool.busy"><cdx-progress-bar aria-label="Loading"/><p v-if="note" class="small">{{ note }}</p></template>
<cdx-message v-if="tool.error" type="error">{{ tool.error }}</cdx-message>`
};
