# Maxtools

Small tools for Wikimedia wikis.

https://maxtools.toolforge.org

## Local setup

```
pip install -r requirements.txt
flask run
```

Tools that only use the wiki API work like this. The ones that read a database need Toolforge.

Run the tests:

```
python -m unittest discover tests
```

## Development

* `settings.py`: who can open the users page, who is blocked, bots, other tools on the first page
* `core`: login, databases, wiki API, page loading
* `web`: templates, styles and shared Vue components

### Add a tool

Make a folder in `tools`, `reports` or `bots` with two files. The folder name is the address, `tools/ip_range_calculator` is `/tools/ip-range-calculator/`.

`tool.py` gets the form and returns the answer:

```python
from core import wiki

title = "Edit count"
about = "How many edits a user has."
where = "Global"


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

These can be added to `tool.py`:

* `login = True`: only for people who are logged in
* `groups = ("steward",)`: only for people in one of these global groups
* `keep = 600` and `fields = ("user",)`: keep the answer for 600 seconds, `fields` are the names in the form
* `recent = True`: show what was searched lately, to everyone

### Add a bot

Add its tool account and username to `bots` in `settings.py`. The bot tasks page reads the `task_status` table, the bot's account has to write its jobs there.

### Add an API

Put a file in `api` with `about`, `params`, `reply` and `run`, like `api/prod.py`. The file name is the address, `api/ip_range.py` is `/api/v1/ip-range`. The docs at `/api/` are made from it.

### Add a link to another tool

Add it to `others` in `settings.py`.

## Deployment

Every push to `main` is deployed. The repo needs the secret `TOOLS_DEPLOY_TOKEN`, from `toolforge components deploy-token create`.

The tool needs these from `toolforge envvars create`: `MAXTOOLS_SECRET_KEY`, `MAXTOOLS_CONSUMER_KEY`, `MAXTOOLS_CONSUMER_SECRET` and `MAXTOOLS_PROXYCHECK_KEY`.

## Privacy

Only logins are saved: username and last login, for a week, in a database other tools can't read.

## License

MIT
