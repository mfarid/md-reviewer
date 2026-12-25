import Foundation

// Only files below the chosen Markdown file's directory may accompany it.
func localImages(for document: URL, paths: [String]) -> [String: String] {
    let root = document.deletingLastPathComponent().resolvingSymlinksInPath()
    let types = ["svg": "svg+xml", "jpg": "jpeg", "jpeg": "jpeg", "png": "png",
                 "webp": "webp", "avif": "avif", "gif": "gif"]
    var result = [String: String]()
    var remaining = 1024 * 1024
    for path in paths {
        guard !path.hasPrefix("/"), !path.split(separator: "/").contains(where: {
            $0.hasPrefix(".") && $0 != "."
        }) else { continue }
        let file = root.appendingPathComponent(path).standardizedFileURL.resolvingSymlinksInPath()
        guard file.path.hasPrefix(root.path + "/"),
              let mime = types[file.pathExtension.lowercased()],
              let info = try? file.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
              info.isRegularFile == true, let size = info.fileSize, size <= remaining,
              let data = try? Data(contentsOf: file), data.count == size else { continue }
        result[path] = "data:image/\(mime);base64," + data.base64EncodedString()
        remaining -= size
    }
    return result
}
