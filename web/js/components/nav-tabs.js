// items: { [name]: label }, the page shows the part of the open one
export const NavTabs = {
  props: { modelValue: String, items: Object },
  emits: ['update:modelValue'],
  template: `<ul class="nav nav-tabs"><li v-for="(label, name) in items" :key="name" :class="{ active: name === modelValue }"><a href="#" :aria-current="name === modelValue || null" @click.prevent="$emit('update:modelValue', name)">{{ label }}</a></li></ul>`
};
