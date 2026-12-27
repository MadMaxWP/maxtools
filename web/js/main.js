import { createApp } from 'vue';
import { page } from 'kit';
import { ChartBox } from './components/chart-box.js';
import { DataTable } from './components/data-table.js';
import { FormField } from './components/form-field.js';
import { LoadingCircle } from './components/loading-circle.js';
import { NavTabs } from './components/nav-tabs.js';
import { PopUp } from './components/pop-up.js';
import { SelectBox } from './components/select-box.js';
import { TimeAgo } from './components/time-ago.js';
import { ToolForm } from './components/tool-form.js';

const { default: view } = await import(page.script);
const app = createApp(view);
// every page can use these
for (const [name, part] of Object.entries({ ChartBox, DataTable, FormField, LoadingCircle, NavTabs, PopUp, SelectBox, TimeAgo, ToolForm })) app.component(name, part);
app.mount('#app');
