# MD Reader 1.1 proposed improvements

These are design proposals for discussion. The current release is 1.0.0.

## Review status

Show a green check for Reviewed, an amber exclamation mark for Changes requested and a grey empty circle for Pending. Use the same symbols in the outline and beside section headings. Retain text labels and update them with the existing review decisions.

## Reading space and comments

Allow the outline and comments panels to collapse independently. Keep both toggles accessible, expand the reading area and preserve reading position, filters and drafts. On narrow screens, open one panel at a time. Remember the preferred layout and let a focus mode toggle hide both panels and restore the previous layout.

When comments are hidden, show a red comment icon beside each paragraph with an open request. Use a count for multiple requests. Show section-wide comments by the heading. Use distinct indicators for private notes and resolved comments. Clicking an indicator opens the comments panel at the relevant comments. Opening or closing a panel must leave any draft and its original paragraph intact.

## Home page search

Add a clearable search box above Recent documents. Search the signed-in reviewer's document titles and optionally the current Markdown text. Match partial words regardless of case, show a result count and keep the most recently updated matches first. Clearing the query restores the list. Keep search local and exclude previous versions and comments by default.

## Progress by source line

Show a compact progress summary beside each home page result and a labelled breakdown in the reader. Count nonblank Markdown source lines in the current version's reviewable sections. Ignore screen wrapping, filters and collapsed panels.

- Reviewed is the share of lines in approved sections.
- Commented is the share of distinct lines in paragraphs with at least one saved comment. Show section-wide and unplaced comments as separate counts because neither identifies a specific paragraph.
- Coverage is the share of lines in either group. Count a line only once even when it has several comments or is already reviewed. A private note or resolved comment can count toward discussion without granting approval.

For a document with 100 eligible lines, 60 reviewed lines and 15 commented lines, including five in reviewed sections, coverage is 70%. Review completion continues to require approval and resolution of all outstanding items. Recalculate after decisions, comments and revisions.

## Comparing an LLM revision today

Export requests through Preview feedback and send them manually to the chosen assistant. Ask for the complete updated Markdown. In the same document, choose Add revision, paste or import the full response, then choose Preview revision and Save version. Compare versions shows the previous version against the current one. History & backup lets the reviewer choose the original or any earlier version against the current one. Nonconsecutive versions support a full-source diff. The detailed section report applies to consecutive revisions. The reviewer verifies and resolves requests.
