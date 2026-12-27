// items: { value, label }
export const SelectBox = {
  props: { modelValue: String, items: Array, label: String },
  emits: ['update:modelValue'],
  template: `<select class="form-control" :value="modelValue" :aria-label="label" @change="$emit('update:modelValue', $event.target.value)"><option v-for="i in items" :key="i.value" :value="i.value">{{ i.label }}</option></select>`
};
