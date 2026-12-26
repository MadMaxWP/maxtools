import { enwiki, plural, useTool } from 'kit';

const columns = [{ id: 'title', label: 'Draft' }, { id: 'edited', label: 'Last edit', kind: 'time' }];

export default {
  setup: () => ({ tool: useTool({}), columns, enwiki, plural }),
  template: `
<tool-form :tool="tool" button="Get the list" note="This takes a few minutes."/>
<template v-if="tool.data">
  <h2>{{ plural(tool.data.rows.length, 'draft') }}</h2>
  <data-table :columns="columns" :rows="tool.data.rows" file="g13" caption="Drafts"><template #title="{ item }"><a :href="enwiki(item)">{{ item }}</a></template></data-table>
</template>`
};
