// `code` between backticks
export const guide = [
  { title: 'The short version', list: [
    'Finish the text first. Every later change is work for the translators of every language.',
    'Put `<languages />` at the top and `<translate>` around the text.',
    'Keep one empty line between paragraphs and after headings. Each part is one unit that is translated alone.',
    'Leave out what is the same in every language: categories, templates, table markup, link targets.',
    'Never write `<!--T:1-->` yourself. The wiki adds it when the page is marked.',
    'Check the page here, save it, then a translation admin marks it.'
  ], good: `<languages />
<translate>
Fréttinga is a small town on an island.

== Services ==

There is a shop, and a [[<tvar name=1>Special:MyLanguage/Ferry</tvar>|ferry]] once a day.
</translate>

[[Category:Towns{{#translation:}}]]` },
  { title: 'What goes inside <translate>', rows: [
    ['Paragraphs', 'Inside', 'With an empty line between them.'],
    ['Headings', 'Inside, with the = signs', '`<translate>` is on the line before the heading.'],
    ['Short lists', 'Inside, as one unit', 'No empty lines between the items.'],
    ['Lists with more than 8 items', 'Each item has its own tags', 'The `*` or `#` stays outside.'],
    ['Tables', 'Only the text of each cell', 'No tags around `{|`, `|-` or `|}`.'],
    ['Files', 'Only the caption', 'Everything inside if the picture has text in it.'],
    ['Alt text and other attributes', 'With `<translate nowrap>`', 'Also for comments in code.'],
    ['Templates', 'Outside', 'Text in a parameter gets its own tags, and the parameter needs a name.'],
    ['Categories', 'Outside', 'With `{{#translation:}}` at the end of the name.'],
    ['Page name', 'Nothing to do', 'It is the first unit. The admin can turn it off when marking.']
  ] },
  { title: 'Units and markers', list: [
    'An empty line ends a unit. A line with only spaces does not.',
    'Markup has to open and close in the same unit.',
    'When a page is marked, the wiki gives every new unit a number. That is automatic, there is nothing to add by hand.',
    'Translations belong to the number and not to the place. That is why a marker always moves with its text.'
  ], good: `<translate>
== Birds == <!--T:1-->

<!--T:2-->
Birds can fly.

This is new and gets its number when the page is marked.
</translate>` },
  { title: 'Links', list: [
    'Add `Special:MyLanguage/` to every page that is or can be translated. It opens in the language of the reader, or in the source language.',
    'Put the target in `<tvar>`, so that translators only see the text.',
    'Not for user pages, talk pages and links to a section of the same page.',
    'Links to Wikipedia articles stay visible, translators can change them to their own Wikipedia.'
  ], good: `[[<tvar name=1>Special:MyLanguage/Help:Contents</tvar>|help pages]]
[[<tvar name=2>mw:Special:MyLanguage/Help:Tables</tvar>|tables]]
[<tvar name=url>https://www.openstreetmap.org</tvar> OpenStreetMap]
[[w:Finland|Finland]]`, bad: `[[Help:Contents|help pages]]
[[<tvar name=1>Special:MyLanguage/Help:Contents|help pages</tvar>]]` },
  { title: 'Variables', list: [
    '`<tvar name=1>...</tvar>` hides something from translators. They see `$1` and put it where it belongs.',
    'Use it for link targets, web addresses, usernames, file names and numbers that change often.',
    'Numbers are fine as names. Use a word when it helps, like `$date`. Only letters, digits and -.',
    'Every variable in a unit has its own name. The next unit can start with 1 again.',
    'A change inside `<tvar>` does not make translations outdated.',
    'Not for names of people and places, some languages write them in their own script.'
  ], good: `We got <tvar name=count>{{formatnum:3567800}}</tvar> edits from <tvar name=user>[[User:Example|Example]]</tvar>.`, bad: `The file is <tvar>extension.json</tvar>.` },
  { title: 'Lists, tables, templates and files', good: `* <translate>First item</translate>
* <translate>Second item</translate>

{| class="wikitable"
! <translate>Version</translate> !! <translate>Status</translate>
|-
| 1.0 || <translate>Stable</translate>
|}

{{Note|1=<translate>Read this first.</translate>}}

[[File:Ball.png|thumb|alt=<translate nowrap>A red ball</translate>|<translate>The first ball</translate>]]`, bad: `<translate>* First item</translate>
<translate>* Second item</translate>
{{Note|<translate>Read this first.</translate>}}
== <translate>Heading</translate> ==` },
  { title: 'Before you mark', list: [
    'Is the text finished, and has somebody else read it? Short sentences and simple words are easier to translate.',
    'Is the page language right? It can be changed with Special:PageLanguage, before the first marking.',
    'Look at the list of units on the marking page. Every unit has to make sense alone.',
    'Templates: turn on translation-aware transclusion.',
    'Is it only for a few languages, or only for a short time? Set priority languages, or discourage the page later.'
  ] },
  { title: 'Changing a page that is marked', text: 'Edit the whole page and not a section, and look at what happens to the markers. The page has to be marked again after the change.', head: ['Change', 'Marker', 'Translations'], rows: [
    ['Small fix', 'Keep it', 'The admin decides if they become outdated.'],
    ['Paragraph written again', 'Remove it', 'Translators start new.'],
    ['Move a unit', 'Move it with the text', 'Stay as they are.'],
    ['New paragraph', 'Do not add one', 'New unit.'],
    ['Delete a unit', 'Delete it too', 'Go away from the page.'],
    ['Split a unit', 'Keep it on the first part', 'The second part is new.'],
    ['Join units', 'Keep only one', 'That one needs an update.']
  ] },
  { title: 'For translators', list: [
    'Copy `$1` and `$name` exactly. Use the same digits, not the ones of your script.',
    'Keep the brackets, the = signs of headings and the `*` or `#` of lists.',
    'Translate the text after the | in a link, not the part before it.',
    'Outdated units have a pink background on the page. Look at what changed in the source and save again.'
  ], good: `[[$1|सहायता पृष्ठ]]`, bad: `[[$१|सहायता पृष्ठ]]` }
];
