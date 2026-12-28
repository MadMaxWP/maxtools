# Maxtools

Small tools for Wikimedia projects: https://maxtools.toolforge.org

## Local setup

```
pip install -r requirements.txt
flask run
```

Tools that read a database only work on Toolforge.

Tests: `python -m unittest discover tests`

## Development

| To add | Do this |
| --- | --- |
| a tool | make a folder in `tools` or `reports` with `tool.py` and `page.js`, copy `tools/xwikiness` to start |
| an API | add a file in `api`, copy `api/ip_range.py` to start |
| a bot | add it to `bots` in `settings.py`, its jobs are read from the `task_status` table |
| a link to another tool | add it to `others` in `settings.py` |

New tools and APIs show up by themselves.

Options for `tool.py`:

| Option | What it does |
| --- | --- |
| `login = True` | needs a login |
| `groups = ("steward",)` | only for these global groups |
| `allowed = ["Name"]` | people who can open it without one of the groups |
| `keep = 600` and `fields = ("user",)` | keep answers for 600 seconds, `fields` are the names in the form |
| `recent = True` | show recent searches |

## Deployment

Every push to `main` is deployed, with the GitHub secret `TOOLS_DEPLOY_TOKEN`.

Set these with `toolforge envvars create`: `MAXTOOLS_SECRET_KEY`, `MAXTOOLS_CONSUMER_KEY`, `MAXTOOLS_CONSUMER_SECRET`, `MAXTOOLS_PROXYCHECK_KEY`.

## Privacy

Only the username and last login are saved, for a week, in a private database.

## License

Maxtools is licensed under the MIT License, except for `tools/translate_check/parser.py`.

The parser is a port of `TranslatablePageParser` and `TranslationUnit` from the [Translate extension](https://www.mediawiki.org/wiki/Extension:Translate) by Niklas Laxström, licensed under GPL-2.0-or-later. It tracks source positions and reports multiple errors in one pass.
