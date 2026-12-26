import { onMounted, ref } from 'vue';

// recent: show what was searched lately
export const ToolForm = {
  props: { tool: Object, button: { type: String, default: 'Search' }, note: String, recent: Boolean },
  setup(p) {
    const list = ref([]);
    onMounted(async () => { if (p.recent) try { list.value = await (await fetch('recent')).json(); } catch (e) {} });
    const open = x => { Object.assign(p.tool.form, x.form); p.tool.run(); };
    const label = x => x.form.user + (x.form.wikis ? ' on ' + x.form.wikis : '');
    return { list, open, label };
  },
  template: `
<form class="form" @submit.prevent="tool.run()">
  <slot/>
  <div class="row"><cdx-button type="submit" action="progressive" weight="primary" :disabled="tool.busy">{{ button }}</cdx-button></div>
</form>
<template v-if="tool.busy"><cdx-progress-bar aria-label="Loading"/><p v-if="note" class="small">{{ note }}</p></template>
<cdx-message v-if="tool.error" type="error">{{ tool.error }}</cdx-message>
<p v-if="tool.data && tool.data.at" class="small">Checked <time-ago :at="tool.data.at"/>. <button type="button" class="aslink" @click="tool.run(true)">Check again</button></p>
<template v-if="list.length && !tool.data && !tool.busy">
  <h2>Recent searches</h2>
  <ul class="plain"><li v-for="x in list" :key="label(x)"><button type="button" class="aslink" @click="open(x)">{{ label(x) }}</button> <span class="small"><time-ago :at="x.at"/></span></li></ul>
</template>`
};
