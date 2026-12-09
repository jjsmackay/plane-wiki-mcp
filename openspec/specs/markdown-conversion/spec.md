# markdown-conversion Specification

## Purpose

Defines how Plane's page editor HTML is represented as markdown, so agents read and write pages in markdown without losing content the editor holds.

## Requirements

### Requirement: Standard blocks become markdown
Headings, paragraphs, bold, italic, strikethrough, inline code, links, hard breaks, bullet and ordered lists (nested), blockquotes, fenced code blocks (with language) and horizontal rules SHALL convert to their CommonMark equivalents.

#### Scenario: Nested list
- **WHEN** a bullet list item contains a nested ordered list
- **THEN** the markdown nests the ordered list under that item with indentation

#### Scenario: Code language
- **WHEN** a code block carries a language
- **THEN** the fence carries the same language

### Requirement: Task lists
Task lists SHALL convert to GFM task items, `- [x]` for checked and `- [ ]` for unchecked.

#### Scenario: Checked item
- **WHEN** a task item is checked
- **THEN** it converts to `- [x] <text>`

### Requirement: Tables
A table whose first row is all header cells, whose cells each hold at most one paragraph of inline content, and which carries no formatting attributes (cell colours, merged cells) SHALL convert to a GFM pipe table; any other table SHALL pass through as raw HTML.

#### Scenario: Simple table
- **WHEN** a table has a header row and single-paragraph cells
- **THEN** it converts to a pipe table, with `|` in cell text escaped

#### Scenario: Complex table
- **WHEN** a cell holds two paragraphs or a list, spans several columns, or has a background colour
- **THEN** the whole table is emitted as raw HTML

### Requirement: Callouts
Callouts SHALL convert to `> [!callout|key=value|...]` blocks carrying every `data-*` attribute of the callout, with the body as quoted markdown. A callout with any other content attribute SHALL pass through as raw HTML.

#### Scenario: Emoji callout
- **WHEN** a callout has emoji 💡 and a gray background
- **THEN** it converts to a quote block whose first line is `[!callout|…]` carrying `logo-in-use=emoji`, `emoji-unicode=💡` and `background=gray`, in the order the attributes appear

### Requirement: Images
Images SHALL convert to markdown images. Uploaded images SHALL use `plane-asset:<asset-id>` as their URL; external images keep their URL. Every image in the page, including any inside raw HTML, SHALL be reported alongside the markdown.

#### Scenario: Uploaded image
- **WHEN** the HTML holds an image component with an asset id
- **THEN** the markdown is `![](plane-asset:<asset-id>)`

#### Scenario: Image inside raw HTML
- **WHEN** an image sits in a table that passes through as raw HTML
- **THEN** its asset id is still reported

### Requirement: Emoji
Inline emoji elements SHALL convert to the emoji character.

#### Scenario: Emoji in heading
- **WHEN** a heading starts with an emoji element for 🏢
- **THEN** the heading text starts with 🏢

### Requirement: Unknown elements pass through
Elements with no markdown form (embeds, mentions, coloured text and any unrecognised tag) SHALL pass through as raw HTML, keeping their content-bearing attributes and dropping only editor bookkeeping attributes (block ids, CSS classes, spacing groups).

#### Scenario: Unknown block
- **WHEN** the HTML holds an `external-embed-component` block
- **THEN** the markdown holds that element as a raw HTML block with its `src` and data attributes

#### Scenario: Unknown inline element
- **WHEN** a paragraph holds a mention element
- **THEN** the element appears inline as raw HTML within the paragraph's markdown

### Requirement: Literal text is escaped
Text that would otherwise be read as markdown syntax or raw HTML SHALL be escaped.

#### Scenario: Asterisks in text
- **WHEN** a paragraph's text is `2 * 3 * 4`
- **THEN** the markdown renders back to the same text, not emphasis

#### Scenario: Line after a hard break
- **WHEN** a paragraph holds a line break followed by `# b`
- **THEN** the markdown renders back as one paragraph with a line break, not a heading

### Requirement: Markdown converts to editor HTML
Markdown SHALL convert to HTML in the shapes Plane's editor uses: paragraphs inside list items and table cells, task lists as `ul[data-type=taskList]` with `li[data-type=taskItem][data-checked]`, code blocks as `pre > code.language-<lang>`, and images as `image-component` blocks.

#### Scenario: Task list
- **WHEN** the markdown holds `- [x] done` and `- [ ] todo` as one list
- **THEN** the HTML is a task list with the first item checked and the second not

#### Scenario: Image in a paragraph
- **WHEN** a paragraph holds text, then an image, then more text
- **THEN** the HTML holds a paragraph, an `image-component` block, and a paragraph, in that order

### Requirement: Callouts convert back
A blockquote whose first line is a `[!callout|…]` header SHALL convert to a callout element carrying the header's attributes, with the rest of the quote as its body.

#### Scenario: Callout
- **WHEN** the markdown holds `> [!callout|emoji-unicode=💡|background=gray]`, a blank quoted line and `> body`
- **THEN** the HTML is a callout `div` with `data-emoji-unicode="💡"`, `data-background="gray"` and a body paragraph

### Requirement: Raw HTML passes through
Raw HTML in the markdown SHALL be written unchanged.

#### Scenario: Embed kept
- **WHEN** the markdown holds an `external-embed-component` element as raw HTML
- **THEN** the HTML holds that element with the same attributes

### Requirement: Round trip
Converting editor-shaped HTML (images as blocks) to markdown, back to HTML, and to markdown again SHALL give the same markdown as the first conversion.

#### Scenario: Adjacent lists stay apart
- **WHEN** a bullet list is followed directly by a task list
- **THEN** the markdown switches bullet marker for the second list and writing it back gives two lists

#### Scenario: Read fixture round trip
- **WHEN** the editor sample page is converted HTML → markdown → HTML → markdown
- **THEN** both markdown results are identical
