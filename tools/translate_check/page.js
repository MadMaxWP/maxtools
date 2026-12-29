import { computed, ref, watch } from 'vue';
import { copy, num, plural, useTool } from 'kit';
import { guide } from './guide.js';

const sites = {
  meta: 'Meta', mediawiki: 'mediawiki.org', commons: 'Commons', wikidata: 'Wikidata', wikimania: 'Wikimania', outreach: 'Outreach', incubator: 'Incubator',
  foundation: 'Foundation wiki', species: 'Wikispecies', wikifunctions: 'Wikifunctions', wikisource: 'Multilingual Wikisource', betawikiversity: 'Beta Wikiversity', test: 'Test Wikipedia'
};
const menu = Object.entries(sites).map(([value, label]) => ({ value, label }));
const kinds = { page: 'Page', text: 'Wikitext', translation: 'Translation', guide: 'How to' };
const levels = { save: ['danger', 'Stops saving'], mark: ['danger', 'Stops marking'], bad: ['warning', 'Mistake'], tip: ['info', 'Tip'] };
const states = {
  save: ['danger', 'The wiki will not save this text.'],
  mark: ['danger', 'This page can be saved, but not marked.'],
  bad: ['warning', 'Review the highlighted mistakes before marking this page.'],
  tip: ['success', 'Only tips came up in these checks.'],
  good: ['success', 'These checks found no issues.'],
  none: ['info', 'This page has no <translate> tags yet.']
};
const unitStates = { new: ['success', 'New'], changed: ['warning', 'Changed'], variables: ['info', 'Only a variable changed'], same: ['default', 'Same'], gone: ['danger', 'Removed'], '': ['default', 'Marked'] };
const pieces = text => text.split('`');

const Mistake = {
  props: { row: Object, open: { type: Number, default: 5 } },
  setup: () => ({ levels, plural, num }),
  template: `
<section class="signals">
  <h3>{{ row.title }} <span class="label" :class="'label-' + levels[row.level][0]">{{ levels[row.level][1] }}</span></h3>
  <p>{{ row.text }}</p>
  <pre v-if="row.example">{{ row.example }}</pre>
  <ul class="list-unstyled places"><li v-for="(p, i) in row.places.slice(0, open)" :key="i"><span v-if="p.line" class="small">Line {{ num(p.line) }}</span> <span class="mono small">{{ p.text }}</span> <template v-if="p.fix"><span class="label label-success">Has a fix</span> <span v-if="p.fix !== 'safe'" class="tiny">translators have to check the unit again</span></template></li></ul>
  <details v-if="row.places.length > open"><summary>{{ plural(row.places.length - open, 'more place') }}</summary><ul class="list-unstyled places"><li v-for="(p, i) in row.places.slice(open)" :key="i"><span class="small">Line {{ num(p.line) }}</span> <span class="mono small">{{ p.text }}</span> <template v-if="p.fix"><span class="label label-success">Has a fix</span> <span v-if="p.fix !== 'safe'" class="tiny">translators have to check the unit again</span></template></li></ul></details>
  <p v-if="row.more" class="small">{{ plural(row.more, 'additional occurrence') }} omitted.</p>
</section>`
};

export default {
  components: { Mistake },
  setup() {
    const tool = useTool({ kind: 'page', site: 'meta', page: '', text: '', language: '' });
    const kind = ref(location.hash === '#guide' ? 'guide' : tool.form.kind), tab = ref('issues'), everything = ref(false), changes = ref(true), copied = ref('');
    watch(kind, name => {
      history.replaceState(null, '', name === 'guide' ? '#guide' : location.pathname);
      Object.assign(tool, { data: null, error: '' });
      if (name !== 'guide') tool.form.kind = name;
    });
    watch(() => tool.data, d => { everything.value = false; if (d && d.state) { tab.value = d.tagged ? 'issues' : 'fixed'; changes.value = d.compared; } });
    // show leftover issues once the page has tags
    const issues = computed(() => (tool.data.tagged ? tool.data.issues : tool.data.fixed.left));
    const count = computed(() => issues.value.reduce((n, r) => n + r.places.length + (r.more || 0), 0));
    const fixed = computed(() => (everything.value && tool.data.all) || tool.data.fixed);
    const units = computed(() => tool.data.units.filter(u => !changes.value || u.state !== 'same'));
    const totals = computed(() => {
      const n = s => tool.data.units.filter(u => u.state === s).length;
      return [n('new') && num(n('new')) + ' new', n('changed') && num(n('changed')) + ' changed', n('variables') && num(n('variables')) + ' with a changed variable', n('gone') && num(n('gone')) + ' removed', n('same') && num(n('same')) + ' the same'].filter(Boolean).join(', ');
    });
    const edit = computed(() => tool.data.site + '/w/index.php?' + new URLSearchParams({ title: tool.data.title, action: 'edit' }));
    const take = async () => {
      copied.value = await copy(fixed.value.text) ? 'Copied' : 'Could not copy';
      setTimeout(() => { copied.value = ''; }, 2000);
    };
    return { tool, kind, kinds, menu, tab, everything, changes, copied, issues, count, fixed, units, totals, edit, take, levels, states, unitStates, guide, pieces, num, plural };
  },
  template: `
<nav-tabs v-model="kind" :items="kinds"/>
<template v-if="kind !== 'guide'">
<tool-form :tool="tool" button="Check">
  <form-field label="Project"><select-box v-model="tool.form.site" :items="menu"/></form-field>
  <form-field v-if="kind !== 'text'" label="Page" help="The name of the source page or a link to it."><input v-model="tool.form.page" class="form-control" required autocapitalize="off" spellcheck="false"></form-field>
  <form-field v-if="kind === 'translation'" label="Language code" help="Like hi, fr or pt-br."><input v-model="tool.form.language" class="form-control" required autocapitalize="off" spellcheck="false"></form-field>
  <form-field v-if="kind === 'text'" label="Wikitext" help="With or without <translate> tags."><textarea v-model="tool.form.text" rows="10" class="form-control mono" required spellcheck="false"></textarea></form-field>
</tool-form>

<template v-if="tool.data && tool.data.state">
  <h2 v-if="tool.data.title"><a :href="tool.data.url">{{ tool.data.title }}</a></h2>
  <div class="alert" :class="'alert-' + states[tool.data.state][0]">{{ states[tool.data.state][1] }}</div>
  <p v-for="n in tool.data.notes" :key="n">{{ n }}</p>
  <p v-if="tool.data.marked" class="small">Last marked <time-ago :at="tool.data.marked"/><template v-if="tool.data.current">, no edits after that</template>.</p>
  <p v-else-if="tool.data.title && tool.data.tagged && !tool.data.known" class="small">The last marked version was not found, so the markers could not be compared.</p>
  <p v-else-if="!tool.data.title && tool.data.tagged" class="small">Markers are only compared with the marked version when you check the page itself.</p>
  <nav-tabs v-model="tab" :items="{ issues: 'Mistakes and tips (' + num(count) + ')', fixed: tool.data.tagged ? 'Fixed text' : 'Text with tags', ...(tool.data.units.length && { units: 'Units (' + num(tool.data.units.length) + ')' }) }"/>

  <div v-show="tab === 'issues'" class="part-body">
    <p v-if="!tool.data.tagged && issues.length" class="small">These are left in the text with tags. The lines are the ones of that text.</p>
    <p v-if="!issues.length" class="empty">Nothing found.</p>
    <mistake v-for="r in issues" :key="r.key + r.text" :row="r"/>
  </div>

  <div v-show="tab === 'fixed'" class="part-body">
    <div v-if="tool.data.all" class="form-group">
      <div class="radio"><label><input v-model="everything" type="radio" :value="false"> Keep the text of marked units unchanged</label></div>
      <div class="radio"><label><input v-model="everything" type="radio" :value="true"> All fixes. Translators have to check the changed units again.</label></div>
    </div>
    <p v-if="!fixed.changes.length" class="empty">There is nothing that can be fixed automatically.</p>
    <template v-else>
      <textarea class="form-control mono" rows="14" readonly :value="fixed.text" aria-label="Fixed text"></textarea>
      <div class="filters"><button type="button" class="btn btn-primary" @click="take">{{ copied || 'Copy' }}</button><a v-if="tool.data.title" class="btn btn-default" :href="edit" target="_blank" rel="noopener">Edit the page</a></div>
      <p class="small">Look at the preview before you save.<template v-if="fixed.left.length && tool.data.tagged"> Left for you: {{ fixed.left.map(r => r.title).join('; ') }}.</template></p>
      <details class="part" :open="fixed.changes.length < 15"><summary><h2>What changed ({{ num(fixed.changes.length) }})</h2></summary>
        <div v-for="(c, i) in fixed.changes" :key="i" class="change"><span class="tiny">Line {{ num(c.line) }}<template v-if="!c.old && !c.new">, empty line {{ c.gone ? 'removed' : 'added' }}</template></span><pre v-if="c.old" class="old">{{ c.old }}</pre><pre v-if="c.new" class="new">{{ c.new }}</pre></div>
      </details>
    </template>
  </div>

  <div v-show="tab === 'units'" class="part-body">
    <p>This is what translators get when the page is marked<template v-if="totals">: {{ totals }}</template>.</p>
    <div v-if="tool.data.compared" class="checkbox"><label><input v-model="changes" type="checkbox"> Hide units that stay the same</label></div>
    <p v-if="!units.length" class="empty">No unit changes.</p>
    <div v-for="(u, i) in units" :key="i" class="signals"><p><b>{{ u.id || 'No number yet' }}</b> <span class="label" :class="'label-' + unitStates[u.state][0]">{{ unitStates[u.state][1] }}</span> <span v-if="u.nowrap" class="small">nowrap</span></p>
      <pre v-if="u.was" class="old">{{ u.was }}</pre><pre :class="u.was && 'new'">{{ u.text }}</pre></div>
  </div>
</template>

<template v-else-if="tool.data && tool.data.rows">
  <h2><a :href="tool.data.url">{{ tool.data.title }}/{{ tool.data.language }}</a></h2>
  <p>{{ num(tool.data.done) }} of {{ plural(tool.data.total, 'unit') }} translated<template v-if="tool.data.outdated">, {{ num(tool.data.outdated) }} outdated</template>.</p>
  <div v-if="tool.data.cut" class="alert alert-warning">This page is very long, only the first units were checked.</div>
  <div v-if="tool.data.done && !tool.data.rows.length" class="alert alert-success">No mistakes found.</div>
  <section v-for="r in tool.data.rows" :key="r.id" class="signals">
    <h3><a :href="r.url" target="_blank" rel="noopener">{{ r.id }}</a></h3>
    <p v-for="i in r.issues" :key="i.title"><span class="label" :class="'label-' + levels[i.level][0]">{{ i.title }}</span> {{ i.text }}</p>
    <pre>{{ r.source }}</pre><pre dir="auto">{{ r.text }}</pre>
  </section>
</template>
</template>

<div v-else class="guide">
  <section v-for="g in guide" :key="g.title">
    <h2>{{ g.title }}</h2>
    <p v-if="g.text">{{ g.text }}</p>
    <ul v-if="g.list"><li v-for="t in g.list" :key="t"><template v-for="(s, i) in pieces(t)" :key="i"><code v-if="i % 2">{{ s }}</code><template v-else>{{ s }}</template></template></li></ul>
    <div v-if="g.rows" class="table-responsive"><table class="table table-bordered"><thead v-if="g.head"><tr><th v-for="h in g.head" :key="h">{{ h }}</th></tr></thead><tbody><tr v-for="r in g.rows" :key="r[0]"><td v-for="(t, n) in r" :key="n"><template v-for="(s, i) in pieces(t)" :key="i"><code v-if="i % 2">{{ s }}</code><template v-else>{{ s }}</template></template></td></tr></tbody></table></div>
    <template v-if="g.good"><h4>Right</h4><pre>{{ g.good }}</pre></template>
    <template v-if="g.bad"><h4>Wrong</h4><pre>{{ g.bad }}</pre></template>
  </section>
</div>`
};
