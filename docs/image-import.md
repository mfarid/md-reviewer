# Image import

Markdown images can use remote HTTP/HTTPS URLs or embedded PNG, JPEG, GIF, WebP, AVIF and SVG images. SVG is rendered through an image element, never inserted into the page as markup.

On macOS, **Choose file** includes images beside the selected Markdown file or in subfolders. The app skips hidden paths, parent paths and links outside that directory.

For an existing review, choose **Locate original Markdown** once and select the Markdown file. MD Reviewer stores missing images with that version, including in JSON backups. You can move the original folder afterward.

To paste an absolute file path, use **Open by path** or press **⌘O**. Enter the path without shell quotes, even if it contains spaces. You can also open a document from Terminal.

```sh
open -a "MD Reviewer" "/absolute/path/to/README.md"
```

For a shorter command, double-click **Install mdreviewer.command** on the disk image and open a new Terminal window. Alternatively, install the launcher from the repository root with `install -m 755 macos/mdreviewer ~/.local/bin/mdreviewer`. This assumes `~/.local/bin` is on your PATH and the app is in Applications. Run `mdreviewer README.md` from the document folder or `mdreviewer "/absolute/path/to/My Notes.md"` from anywhere.

Each open creates a new review in the last selected workspace. The first launch defaults to Personal. Use Documents to resume an existing review. The Mac app accepts UTF-8 .md, .markdown and .txt files up to 1 MiB. Path and Terminal imports store local images separately from the original text. The native reader loads up to 1 MiB of local image files per selection.

To import a cloned repository, select **Choose folder with images**, choose the repository folder, then select the Markdown file if more than one exists. Relative image paths resolve from that Markdown file, including subfolders and parent folders within the selected tree. Only referenced images are embedded. Duplicate basenames in different folders are resolved using their full paths.

Alternatively, use **Choose file** followed by **Attach companion images**. This matches unique filenames; select the folder instead if different images share a filename.

For folder and companion imports the 1 MiB limit includes embedded images. Remote images require network access. Failed Wikimedia thumbnails retry the original image automatically. Other failures offer **Retry image**.
