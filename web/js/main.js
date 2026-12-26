import { createApp } from 'vue';
import * as codex from '@wikimedia/codex';
import { page } from 'kit';
import { ChartBox } from './components/chart-box.js';
import { DataTable } from './components/data-table.js';
import { TimeAgo } from './components/time-ago.js';
import { ToolForm } from './components/tool-form.js';

const { default: view } = await import(page.script);
const app = createApp(view);
// every page can use all of codex and these
for (const [name, x] of Object.entries(codex)) if (name.startsWith('Cdx')) app.component(name, x);
app.component('ChartBox', ChartBox).component('DataTable', DataTable).component('TimeAgo', TimeAgo).component('ToolForm', ToolForm);
app.mount('#app');
