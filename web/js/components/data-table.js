import { computed, ref, watch } from 'vue';
import { download, num } from 'kit';

// columns: { id, label, kind: 'number' or 'time', by: row => value to sort by }
// file: name for the csv, without it there is no button
// a slot with the name of a column draws its cells
const size = 50;
export const DataTable = {
  props: { columns: Array, rows: Array, caption: String, file: String, empty: { type: String, default: 'Nothing found.' } },
  setup(p) {
    const by = ref(''), down = ref(false), start = ref(0);
    // up, down, then back to the first order
    function sort(id) {
      if (by.value !== id) { by.value = id; down.value = false; } else if (!down.value) down.value = true; else by.value = '';
      start.value = 0;
    }
    const sorted = computed(() => {
      const c = p.columns.find(x => x.id === by.value);
      if (!c) return p.rows;
      const value = c.by || (r => r[c.id]), way = down.value ? -1 : 1;
      const order = c.kind === 'number' ? (a, b) => value(a) - value(b) : (a, b) => String(value(a)).localeCompare(String(value(b)));
      return [...p.rows].sort((a, b) => way * order(a, b));
    });
    watch(() => p.rows, () => { start.value = 0; });
    const shown = computed(() => sorted.value.slice(start.value, start.value + size));
    const save = () => {
      const list = p.columns.filter(c => c.file !== false);
      download(p.file, [list.map(c => c.label), ...sorted.value.map(r => list.map(c => (c.by ? c.by(r) : r[c.id])))]);
    };
    return { by, down, start, sort, shown, size, num, save };
  },
  inheritAttrs: false,
  template: `
<div class="table-responsive" v-bind="$attrs"><table class="table table-bordered table-striped">
  <caption class="sr-only">{{ caption }}</caption>
  <thead><tr><th v-for="c in columns" :key="c.id" scope="col" :class="{ number: c.kind === 'number' }" :aria-sort="by !== c.id ? null : down ? 'descending' : 'ascending'">
    <button v-if="rows.length > 1 && c.label" type="button" class="sort" :class="by === c.id && (down ? 'down' : 'up')" @click="sort(c.id)">{{ c.label }}</button><template v-else>{{ c.label }}</template>
  </th></tr></thead>
  <tbody>
    <tr v-for="(row, i) in shown" :key="start + i"><td v-for="c in columns" :key="c.id" :class="{ number: c.kind === 'number' }">
      <slot :name="c.id" :row="row" :item="row[c.id]"><time-ago v-if="c.kind === 'time'" :at="row[c.id]"/><template v-else>{{ c.kind === 'number' ? num(row[c.id]) : row[c.id] }}</template></slot>
    </td></tr>
    <tr v-if="!rows.length"><td :colspan="columns.length" class="text-muted">{{ empty }}</td></tr>
  </tbody>
</table></div>
<div v-if="rows.length > size" class="pages">
  <div class="btn-group"><button type="button" class="btn btn-default btn-sm" :disabled="!start" @click="start -= size">Previous</button><button type="button" class="btn btn-default btn-sm" :disabled="start + size >= rows.length" @click="start += size">Next</button></div>
  <span class="small">{{ num(start + 1) }} to {{ num(Math.min(start + size, rows.length)) }} of {{ num(rows.length) }}</span>
</div>
<p v-if="file && rows.length" class="small"><button type="button" class="aslink" @click="save">Download as CSV</button></p>`
};
