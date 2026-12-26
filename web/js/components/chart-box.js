import { onMounted, onUnmounted, ref, watch } from 'vue';
import { page } from 'kit';

let loading = null;
const load = () => (loading ||= new Promise((resolve, reject) => {
  const s = document.createElement('script');
  s.src = page.chart; s.onload = resolve; s.onerror = reject;
  document.head.append(s);
}));

export const ChartBox = {
  props: { type: String, labels: Array, sets: Array, options: Object, label: String },
  setup(p) {
    const canvas = ref(null), failed = ref(false);
    let chart = null;
    const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    async function draw() {
      try { await load(); } catch (e) { failed.value = true; return; }
      if (!canvas.value) return;
      if (chart) chart.destroy();
      window.Chart.defaults.color = css('--color-base');
      window.Chart.defaults.borderColor = css('--border-color-muted') || css('--border-color-subtle');
      chart = new window.Chart(canvas.value, {
        type: p.type, data: { labels: p.labels, datasets: p.sets.map(s => ({ borderWidth: 0, ...s })) },
        options: { maintainAspectRatio: false, animation: false, plugins: { legend: { position: 'bottom', display: p.type === 'pie' || p.sets.length > 1 } }, ...p.options }
      });
    }
    onMounted(() => { draw(); window.addEventListener('theme', draw); });
    onUnmounted(() => { window.removeEventListener('theme', draw); if (chart) chart.destroy(); });
    watch(() => [p.labels, p.sets], draw);
    return { canvas, failed };
  },
  template: `<div class="chart"><canvas v-show="!failed" ref="canvas" role="img" :aria-label="label"></canvas><p v-if="failed" class="empty">The chart could not be loaded.</p></div>`
};
