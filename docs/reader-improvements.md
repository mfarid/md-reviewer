# Reading and reviewing in MD Reviewer 1.1

## Find documents

On **Documents**, type part of a title above **Recent documents**. Select **Include document text** to search the latest Markdown as well. The search ignores case and keeps recent matches first. It only searches the signed-in account's documents. Comments, drafts and older versions stay out of the results. Use the **×** to clear the search.

## Review status and comments

A green check marks a reviewed section. An amber exclamation mark signals an open change request. An empty circle means pending. These appear in the outline and beside each section heading. The labels remain visible in the outline and next to the decision button.

Use the speech bubble on a paragraph or **Comment** beside the heading. The icon stays visible when comments are hidden. A red bubble indicates an open request, blue indicates a private note with no open requests, and green means every comment at that location has been resolved. A number means multiple comments share the location.

Select an icon to open the comments panel and highlight the matching comments. If your unfinished draft belongs elsewhere, save or clear the draft before writing at a new location. Looking up a different comment preserves the existing draft's quote.

## Adjust the reading area

Use the toolbar to toggle either panel. The **×** in a panel closes it. Desktop panel preferences are saved in this browser when local storage is available. **Focus** temporarily hides both panels and **Restore panels** returns to the previous layout. On smaller screens, panels open one at a time over the document. Use Escape to dismiss one.

| Action | Keyboard shortcut |
|---|---|
| Toggle outline | Alt + Shift + O |
| Toggle comments in reading view | Alt + Shift + C |
| Toggle desktop focus mode | Alt + Shift + F |

On Mac, use Option for Alt.

## Understand line coverage

The home page and reader show progress for the current saved version. Each nonblank Markdown source line within a reviewable section counts once. Wrapped text, blank lines and a standalone document title outside review sections do not inflate the total. Filters leave the counts unchanged.

- **Reviewed** counts lines in approved sections.
- **Commented** counts lines in paragraphs with saved comments, including private notes and resolved comments. Section-wide and unplaced comments have separate counts because they have no specific paragraph.
- **Covered** counts lines in either group once. With 100 eligible lines, 60 reviewed and 15 commented, including five in reviewed sections, coverage is 70%.

Even with full coverage, use the section decisions, outstanding requests and removal acknowledgements to determine whether the review is complete.

## Compare a revision from an LLM

1. Use **Preview feedback** and send the exported requests manually to your chosen assistant. Request the entire revised Markdown.
2. Use **Add revision** in the same document. Paste the response or import a file. Choose **Preview revision** before **Save version**.
3. Select **Compare versions** for the latest changes. **Original version** compares v1 with the current version. **Previous version** returns to the most recent pair.
4. To inspect older drafts, choose **From** and **To** and press **Compare selected**. For example, while reviewing v3, compare v1 with v2. The **Showing** label identifies the displayed pair. Viewing a comparison leaves the active version unchanged.
5. Consecutive versions with a saved change report include section changes. Any chronological pair supports full-source comparison. Review the changes and resolve requests yourself.
