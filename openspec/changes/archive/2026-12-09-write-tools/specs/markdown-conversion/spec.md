# Spec Delta

## ADDED Requirements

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
