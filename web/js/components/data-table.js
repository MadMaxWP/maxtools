import { computed, ref } from 'vue';
import { download, num } from 'kit';

// columns: { id, label, kind: 'number' or 'time', by: row => value to sort by }
// file: name for the csv, without it there is no button
// a slot with the name of a column draws its cells
export const DataTable = {
  props: { columns: Array, rows: Array, caption: String, file: String, empty: { type: String, default: 'Nothing found.' } },
  setup(p) {
    const sort = ref({});
    const cols = computed(() => p.columns.map(c => ({ id: c.id, label: c.label, allowSort: p.rows.length > 1, textAlign: c.kind === 'number' ? 'number' : 'start' })));
    const sorted = computed(() => {
      const [id, way] = Object.entries(sort.value)[0] || [];
      if (!id || way === 'none') return p.rows;
      const c = p.columns.find(x => x.id === id), by = c.by || (r => r[id]);
      const order = c.kind === 'number' ? (a, b) => by(a) - by(b) : (a, b) => String(by(a)).localeCompare(String(by(b)));
      return [...p.rows].sort((a, b) => (way === 'asc' ? order(a, b) : order(b, a)));
    });
    const save = () => {
      const list = p.columns.filter(c => c.file !== false);
      download(p.file, [list.map(c => c.label), ...sorted.value.map(r => list.map(c => (c.by ? c.by(r) : r[c.id])))]);
    };
    return { sort, cols, sorted, num, save };
  },
  inheritAttrs: false,
  template: `
<cdx-table class="table" v-bind="$attrs" v-model:sort="sort" :caption="caption" hide-caption :columns="cols" :data="sorted" :paginate="rows.length > 50" :pagination-size-default="50" pagination-position="bottom">
  <template v-for="c in columns" :key="c.id" #['item-'+c.id]="{ item, row }">
    <slot :name="c.id" :row="row" :item="item"><time-ago v-if="c.kind === 'time'" :at="item"/><template v-else>{{ c.kind === 'number' ? num(item) : item }}</template></slot>
  </template>
  <template #empty-state>{{ empty }}</template>
</cdx-table>
<p v-if="file && rows.length" class="save"><button type="button" class="aslink" @click="save">Download as CSV</button></p>`
};
