// label and help around an input
export const FormField = {
  props: { label: String, help: String, optional: Boolean },
  template: `
<div class="form-group"><label><span class="name">{{ label }}</span><span v-if="optional" class="text-muted normal"> (optional)</span><slot/></label>
<p v-if="help" class="help-block">{{ help }}</p></div>`
};
