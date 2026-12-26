import { page, wikiUrl } from 'kit';

export default {
  setup: () => ({
    rows: page.data, central: name => wikiUrl('https://meta.wikimedia.org', 'Special:CentralAuth/' + name),
    columns: [{ id: 'user', label: 'User' }, { id: 'last', label: 'Last login', kind: 'time' }]
  }),
  template: `
<data-table :columns="columns" :rows="rows" caption="Users" empty="Nobody has logged in yet.">
  <template #user="{ item }"><a :href="central(item)">{{ item }}</a></template>
</data-table>`
};
