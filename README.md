# Maxtools

Small tools for Wikimedia wikis.

https://maxtools.toolforge.org

## Add a tool

Make a folder in `tools`, `reports` or `bots` with two files. The folder name is the address, `tools/ip_range_calculator` is `/tools/ip-range-calculator/`.

`tool.py` gets the form and returns the answer:

```python
from core import wiki

title = "Edit count"
about = "How many edits a user has on all wikis."
# login = True


def run(args):
    name = wiki.username(args)
    return {"edits": sum(w["edits"] for w in wiki.global_edits(name))}
```

`page.js` is a Vue component, all of Codex can be used in it:

```js
import { num, useTool } from 'kit';

export default {
  setup: () => ({ tool: useTool({ user: '' }), num }),
  template: `
<tool-form :tool="tool">
  <cdx-field><template #label>Username</template><cdx-text-input v-model="tool.form.user"/></cdx-field>
</tool-form>
<p v-if="tool.data">{{ num(tool.data.edits) }} edits</p>`
};
```

It shows up on the first page by itself. `raise Problem("...")` from `core.errors` shows a message to the user.

## Files

* `settings.py`: who can open the users page, who is blocked, bots
* `core`: login, databases, wiki API, page loading
* `web`: templates, styles and shared Vue components
* `schema.sql`: the only table it writes to, username with first and last login

## Run it

```
pip install -r requirements.txt
flask run
```

## Deploy

Every push to `main` is deployed. The repo needs the secret `TOOLS_DEPLOY_TOKEN`, from `toolforge components deploy-token create`.

The tool needs these from `toolforge envvars create`: `MAXTOOLS_SECRET_KEY`, `MAXTOOLS_CONSUMER_KEY`, `MAXTOOLS_CONSUMER_SECRET` and `MAXTOOLS_PROXYCHECK_KEY`.

## License

MIT
