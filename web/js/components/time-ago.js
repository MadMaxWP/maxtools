import { computed, ref } from 'vue';
import { ago } from 'kit';

// hover shows the time, on a phone a tap does
export const TimeAgo = {
  props: { at: String },
  setup(p) {
    const full = computed(() => p.at.replace('T', ' ').replace('Z', ' UTC'));
    return { ago, full, open: ref(false) };
  },
  template: `<time v-if="at" class="ago" :datetime="at" :title="full" @click="open = !open">{{ open ? full : ago(at) }}</time><span v-else>-</span>`
};
