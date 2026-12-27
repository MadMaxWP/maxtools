import { onMounted, ref } from 'vue';

// the browser keeps the focus inside and closes it with esc
export const PopUp = {
  props: { title: String },
  emits: ['close'],
  setup() {
    const box = ref(null);
    onMounted(() => box.value.showModal());
    return { box };
  },
  template: `
<dialog ref="box" class="modal-content" :aria-label="title" @close="$emit('close')" @click.self="box.close()">
  <div class="modal-header"><button type="button" class="close" aria-label="Close" @click="box.close()">&times;</button><h4 class="modal-title">{{ title }}</h4></div>
  <div class="modal-body"><slot/></div>
</dialog>`
};
