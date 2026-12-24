import AppKit
import WebKit

final class ReaderApp: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    let server = Process()
    let lifetime = Pipe()
    let startup = Pipe()
    var window: NSWindow!
    var web: WKWebView!
    var origin: URL?
    let token = UUID().uuidString + UUID().uuidString

    func applicationDidFinishLaunching(_ notification: Notification) {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        web = WKWebView(frame: .zero, configuration: config)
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
        picker.beginSheetModal(for: window) { completionHandler($0 == .OK ? picker.urls : nil) }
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
appMenu.addItem(withTitle: "Quit MD Reviewer", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
item.submenu = appMenu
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
