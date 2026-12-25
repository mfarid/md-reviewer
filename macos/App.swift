import AppKit
import WebKit

// WebKit gives JS the dropped file but omits its directory. Retain the Finder
// URL for the same one-shot image lookup used by the file picker.
final class DocumentWebView: WKWebView {
    var receiveDrop: ((URL?) -> Void)?

    override func performDragOperation(_ sender: NSDraggingInfo) -> Bool {
        let urls = sender.draggingPasteboard.readObjects(forClasses: [NSURL.self],
            options: [.urlReadingFileURLsOnly: true]) as? [URL]
        let file = urls?.count == 1 ? urls?.first : nil
        receiveDrop?(file)
        let accepted = super.performDragOperation(sender)
        if !accepted { receiveDrop?(nil) }
        return accepted
    }
}

final class ReaderApp: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate, WKScriptMessageHandlerWithReply {
    var selectedMarkdown: URL?
    var pending = [URL]()
    var ready = false
    var opening = false

    func application(_ application: NSApplication, open urls: [URL]) {
        pending.append(contentsOf: urls)
        openNext()
    }

    func openNext() {
        guard ready, !opening, !pending.isEmpty else { return }
        let file = pending.removeFirst()
        guard file.isFileURL, ["md", "markdown", "txt"].contains(file.pathExtension.lowercased()),
              let info = try? file.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
              info.isRegularFile == true, let size = info.fileSize, size <= 1024 * 1024,
              let data = try? Data(contentsOf: file), data.count == size,
              let source = String(data: data, encoding: .utf8) else {
            showOpenError("Choose a readable UTF-8 .md, .markdown or .txt file up to 1 MiB.")
            return
        }
        opening = true
        selectedMarkdown = file
        web.callAsyncJavaScript("return await window.openMarkdown(source, filename)",
            arguments: ["source": source, "filename": file.lastPathComponent], in: nil, in: .page) { result in
            self.opening = false
            self.selectedMarkdown = nil
            switch result {
            case .success(let value):
                if let error = value as? String, !error.isEmpty { self.showOpenError(error) }
                else { self.openNext() }
            case .failure: self.showOpenError("Please try opening the file again.")
            }
        }
    }

    func showOpenError(_ message: String) {
        let alert = NSAlert()
        alert.messageText = "Could not open document"
        alert.informativeText = message
        alert.beginSheetModal(for: window) { _ in self.openNext() }
    }

    @objc func openPath(_ sender: Any?) {
        let alert = NSAlert()
        alert.messageText = "Open by absolute path"
        let field = NSTextField(frame: NSRect(x: 0, y: 0, width: 430, height: 26))
        field.placeholderString = "/Users/name/Documents/README.md"
        alert.accessoryView = field
        alert.addButton(withTitle: "Open")
        alert.addButton(withTitle: "Cancel")
        alert.window.initialFirstResponder = field
        alert.beginSheetModal(for: window) { response in
            guard response == .alertFirstButtonReturn else { return }
            let path = (field.stringValue.trimmingCharacters(in: .whitespacesAndNewlines) as NSString).expandingTildeInPath
            guard path.hasPrefix("/") else { self.showOpenError("Enter an absolute file path."); return }
            self.pending.append(URL(fileURLWithPath: path))
            self.openNext()
        }
    }

    let server = Process()
    let lifetime = Pipe()
    let startup = Pipe()
    var window: NSWindow!
    var web: WKWebView!
    var origin: URL?
    let token = UUID().uuidString + UUID().uuidString

    func applicationDidFinishLaunching(_ notification: Notification) {
        if let arg = CommandLine.arguments.dropFirst().first, !arg.hasPrefix("-"), pending.isEmpty {
            pending.append(URL(fileURLWithPath: arg))
        }
        let config = WKWebViewConfiguration()
        config.userContentController.addScriptMessageHandler(self, contentWorld: .page, name: "desktop")
        config.websiteDataStore = .nonPersistent()
        config.userContentController.addScriptMessageHandler(self, contentWorld: .page, name: "localImages")
        let reader = DocumentWebView(frame: .zero, configuration: config)
        reader.receiveDrop = { [weak self] url in
            guard let self, !self.opening else { return }
            self.selectedMarkdown = url
        }
        web = reader
        web.navigationDelegate = self
        web.uiDelegate = self
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1200, height: 800),
                          styleMask: [.titled, .closable, .miniaturizable, .resizable],
                          backing: .buffered, defer: false)
        window.title = "MD Reviewer"
        window.contentView = web
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        do {
            let folder = try FileManager.default.url(for: .applicationSupportDirectory,
                in: .userDomainMask, appropriateFor: nil, create: true)
                // Keep the original desktop workspace after the product rename.
                .appendingPathComponent("MD Reader", isDirectory: true)
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true,
                attributes: [.posixPermissions: 0o700])
            server.executableURL = Bundle.main.resourceURL!.appendingPathComponent("reader-server/reader-server")
            server.environment = ["MDREADER_DESKTOP_DB": folder.appendingPathComponent("workspace.sqlite3").path,
                "DJANGO_SECRET_KEY": UUID().uuidString + UUID().uuidString, "APP_DB_PASSWORD": "",
                "MDREADER_DESKTOP_TOKEN": token]
            server.standardInput = lifetime
            server.standardOutput = startup
            server.standardError = FileHandle.standardError
            try server.run()
            DispatchQueue.global().async {
                let data = self.startup.fileHandleForReading.availableData
                DispatchQueue.main.async { self.load(data) }
            }
        } catch { fail(error.localizedDescription) }
    }

    func load(_ data: Data) {
        guard let number = String(data: data, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines),
              let port = UInt16(number), port > 0,
              let url = URL(string: "http://127.0.0.1:\(port)/"),
              let cookie = HTTPCookie(properties: [.name: "mdreader_desktop", .value: token,
                  .domain: "127.0.0.1", .path: "/", .discard: "TRUE", HTTPCookiePropertyKey("HttpOnly"): "TRUE"])
        else { fail("The bundled reader service did not start."); return }
        origin = url
        web.configuration.websiteDataStore.httpCookieStore.setCookie(cookie) { self.web.load(URLRequest(url: url)) }
    }

    func fail(_ detail: String) {
        let alert = NSAlert()
        alert.messageText = "MD Reviewer could not start"
        alert.informativeText = detail
        alert.runModal()
        NSApp.terminate(nil)
    }

    @objc func showAbout(_ sender: Any?) {
        let info = Bundle.main.infoDictionary ?? [:]
        let version = info["CFBundleShortVersionString"] as? String ?? "Unknown"
        let build = info["CFBundleVersion"] as? String ?? "Unknown"
        let date = info["MDReviewerBuildDate"] as? String ?? "Unknown"
        let credits = NSAttributedString(string: "Author: Farid (mfarid)\nBuild date: \(date)\nMIT License · github.com/mfarid/md-reviewer",
            attributes: [.font: NSFont.systemFont(ofSize: 12)])
        NSApp.orderFrontStandardAboutPanel(options: [
            .applicationName: "MD Reviewer",
            .applicationVersion: version,
            .version: build,
            .credits: credits,
        ])
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        try? lifetime.fileHandleForWriting.close()
        if server.isRunning { server.terminate() }
    }

    func webView(_ view: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let url = action.request.url
        if action.shouldPerformDownload && (url?.scheme == "blob" || url?.port == origin?.port) {
            decisionHandler(.download)
        } else {
            decisionHandler(url?.scheme == "http" && url?.host == "127.0.0.1" &&
                            url?.port == origin?.port ? .allow : .cancel)
        }
    }

    func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
        ready = true
        openNext()
        view.evaluateJavaScript("document.querySelector('.library h1')?.textContent") { value, _ in
            if value as? String == "Documents" { NSLog("MD Reviewer workspace loaded") }
        }
    }

    func webView(_ view: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!,
                 withError error: Error) {
        fail(error.localizedDescription)
    }

    func webView(_ view: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let picker = NSOpenPanel()
        picker.allowsMultipleSelection = parameters.allowsMultipleSelection
        picker.canChooseDirectories = parameters.allowsDirectories
        picker.canChooseFiles = !parameters.allowsDirectories
        selectedMarkdown = nil
        picker.beginSheetModal(for: window) { response in
            if response == .OK, !parameters.allowsDirectories, let file = picker.url,
               ["md", "markdown", "txt"].contains(file.pathExtension.lowercased()) {
                self.selectedMarkdown = file
            }
            completionHandler(response == .OK ? picker.urls : nil)
        }
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        guard message.frameInfo.isMainFrame, message.frameInfo.securityOrigin.host == "127.0.0.1",
              message.frameInfo.securityOrigin.port == origin?.port else {
            replyHandler(nil, "Invalid origin")
            return
        }
        if message.name == "desktop" {
            let defaults = UserDefaults.standard
            if let command = message.body as? String {
                if command == "path" { openPath(nil) }
                else if UUID(uuidString: command) != nil { defaults.set(command, forKey: "lastWorkspace") }
            }
            replyHandler(defaults.string(forKey: "lastWorkspace") ?? "", nil)
            return
        }
        guard let file = selectedMarkdown, let paths = message.body as? [String] else {
            replyHandler([String: String](), nil)
            return
        }
        selectedMarkdown = nil
        replyHandler(localImages(for: file, paths: paths), nil)
    }

    func webView(_ view: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse,
                  suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        let picker = NSSavePanel()
        picker.nameFieldStringValue = suggestedFilename
        picker.beginSheetModal(for: window) { completionHandler($0 == .OK ? picker.url : nil) }
    }

    func webView(_ view: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String,
                 defaultText: String?, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping (String?) -> Void) {
        let alert = NSAlert()
        alert.messageText = prompt
        let input = NSTextField(string: defaultText ?? "")
        input.frame = NSRect(x: 0, y: 0, width: 320, height: 24)
        alert.accessoryView = input
        alert.addButton(withTitle: "Create")
        alert.addButton(withTitle: "Cancel")
        alert.window.initialFirstResponder = input
        alert.beginSheetModal(for: window) {
            completionHandler($0 == .alertFirstButtonReturn ? input.stringValue : nil)
        }
    }

    func webView(_ view: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let alert = NSAlert()
        alert.messageText = message
        alert.addButton(withTitle: "Continue")
        alert.addButton(withTitle: "Cancel")
        alert.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn) }
    }
}

let app = NSApplication.shared
let delegate = ReaderApp()
app.delegate = delegate
app.setActivationPolicy(.regular)
let menu = NSMenu()
let item = NSMenuItem()
menu.addItem(item)
let appMenu = NSMenu()
let aboutItem = appMenu.addItem(withTitle: "About MD Reviewer", action: #selector(ReaderApp.showAbout(_:)), keyEquivalent: "")
aboutItem.target = delegate
appMenu.addItem(.separator())
appMenu.addItem(withTitle: "Quit MD Reviewer", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
item.submenu = appMenu
let fileItem = NSMenuItem()
menu.addItem(fileItem)
let fileMenu = NSMenu(title: "File")
fileMenu.addItem(withTitle: "Open by Path…", action: #selector(ReaderApp.openPath(_:)), keyEquivalent: "o").target = delegate
fileItem.submenu = fileMenu
let editItem = NSMenuItem()
menu.addItem(editItem)
let editMenu = NSMenu(title: "Edit")
for (title, action, key) in [("Cut", "cut:", "x"), ("Copy", "copy:", "c"),
                             ("Paste", "paste:", "v"), ("Select All", "selectAll:", "a")] {
    editMenu.addItem(withTitle: title, action: Selector(action), keyEquivalent: key)
}
editItem.submenu = editMenu
app.mainMenu = menu
app.run()
