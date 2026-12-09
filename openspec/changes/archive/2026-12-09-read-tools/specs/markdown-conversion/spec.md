# Spec Delta

## Purpose

Defines how Plane's page editor HTML is represented as markdown, so agents read and write pages in markdown without losing content the editor holds.

## ADDED Requirements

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
