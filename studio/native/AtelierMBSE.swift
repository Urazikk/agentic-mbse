import Cocoa
import Darwin
import WebKit

private let origin = URL(string: "http://127.0.0.1:18741")!
private let engineVersion = "2.1.0-preview"
private let files = FileManager.default

private func dossierAtelier() -> URL {
    let voisin = Bundle.main.bundleURL.deletingLastPathComponent()
    let moteurInclus = Bundle.main.resourceURL!.appendingPathComponent("Backend/AtelierEngine")
    // Seul le lanceur de développement dépend du dépôt voisin. Une application autonome
    // utilise le stockage standard macOS : SQLite peut être bloqué dans un Bureau protégé.
    if !files.isExecutableFile(atPath: moteurInclus.path) &&
        files.fileExists(atPath: voisin.appendingPathComponent("Application/AGENTS.md").path) {
        return voisin
    }
    // Une application déplacée dans Applications n'écrit jamais dans son bundle ni dans /Applications.
    return files.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("Atelier MBSE V2", isDirectory: true)
}

private func isLocal(_ url: URL?) -> Bool {
    guard let url else { return false }
    return url.scheme == "http" && url.host == "127.0.0.1" && url.port == 18741 &&
        url.user == nil && url.password == nil
}

private func isArtifact(_ url: URL?) -> Bool {
    guard isLocal(url), let path = url?.path else { return false }
    return path.range(of: #"^/api/sessions/[A-Za-z0-9_-]+/artifacts/[A-Za-z0-9_.-]+$"#,
                      options: .regularExpression) != nil
}

private final class HealthCheck: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

private func enregistrerLivrable(_ temporaire: URL, proposition: String?, dans dossier: URL) throws -> URL {
    try files.createDirectory(at: dossier, withIntermediateDirectories: true)
    let brut = ((proposition ?? "Livrable") as NSString).lastPathComponent
    let nettoye = brut.components(separatedBy: CharacterSet.controlCharacters.union(CharacterSet(charactersIn: ":/\\")))
        .joined(separator: "_").trimmingCharacters(in: .whitespacesAndNewlines)
    let nom = nettoye.isEmpty || nettoye.hasPrefix(".") ? "Livrable" : nettoye
    let base = String((nom as NSString).deletingPathExtension.prefix(45))
    let ext = String((nom as NSString).pathExtension.prefix(12))
    let provisoire = dossier.appendingPathComponent(".atelier-" + UUID().uuidString)
    defer { try? files.removeItem(at: provisoire) }
    try files.copyItem(at: temporaire, to: provisoire)
    var index = 1
    while true {
        let suffixe = index == 1 ? "" : " (\(index))"
        let destination = dossier.appendingPathComponent(base + suffixe + (ext.isEmpty ? "" : "." + ext))
        if renamex_np(provisoire.path, destination.path, UInt32(RENAME_EXCL)) == 0 { return destination }
        let erreur = errno
        guard erreur == EEXIST else { throw NSError(domain: NSPOSIXErrorDomain, code: Int(erreur)) }
        index += 1
    }
}

@MainActor
private final class Atelier: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    private let root = dossierAtelier()
    private let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1200, height: 800),
                                  styleMask: [.titled, .closable, .miniaturizable, .resizable],
                                  backing: .buffered, defer: false)
    private let web = WKWebView()
    private let headline = NSTextField(labelWithString: "")
    private let descriptionLabel = NSTextField(wrappingLabelWithString: "")
    private let retry = NSButton(title: "Réessayer", target: nil, action: nil)
    private let panel = NSView()
    private let downloadBar = NSStackView()
    private let downloadLabel = NSTextField(labelWithString: "")
    private let reveal = NSButton(title: "Afficher dans le Finder", target: nil, action: nil)
    private var latestDownload: URL?
    private lazy var transfers = URLSession(configuration: .ephemeral, delegate: HealthCheck(), delegateQueue: nil)
    private var process: Process?
    private var generation = 0
    private var quitting = false
    private var ready = false
    private var preparing = false
    private lazy var health = URLSession(configuration: .ephemeral, delegate: HealthCheck(), delegateQueue: nil)

    func applicationDidFinishLaunching(_ notification: Notification) {
        makeMenu()
        window.title = "Atelier MBSE · Agentic MBSE V2"
        window.minSize = NSSize(width: 700, height: 460)
        window.isReleasedWhenClosed = false
        window.setFrameAutosaveName("AtelierMBSEV2")
        window.center()
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = false
        let content = NSView()
        window.contentView = content
        panel.translatesAutoresizingMaskIntoConstraints = false
        content.addSubview(panel)
        panel.wantsLayer = true
        panel.layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor
        headline.font = .systemFont(ofSize: 24, weight: .semibold)
        descriptionLabel.textColor = .secondaryLabelColor
        descriptionLabel.maximumNumberOfLines = 5
        retry.target = self
        retry.action = #selector(begin)
        let stack = NSStackView(views: [headline, descriptionLabel, retry])
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 13
        stack.translatesAutoresizingMaskIntoConstraints = false
        panel.addSubview(stack)
        downloadLabel.lineBreakMode = .byTruncatingMiddle
        downloadLabel.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        reveal.target = self
        reveal.action = #selector(showDownload)
        downloadBar.orientation = .horizontal
        downloadBar.spacing = 12
        downloadBar.edgeInsets = .init(top: 6, left: 16, bottom: 6, right: 16)
        let dismiss = NSButton(title: "Fermer", target: self, action: #selector(hideDownloadBar))
        for item in [downloadLabel, reveal, dismiss] { downloadBar.addArrangedSubview(item) }
        downloadBar.isHidden = true
        let mainStack = NSStackView(views: [web, downloadBar])
        mainStack.orientation = .vertical
        mainStack.spacing = 0
        mainStack.alignment = .leading
        mainStack.translatesAutoresizingMaskIntoConstraints = false
        content.addSubview(mainStack, positioned: .below, relativeTo: panel)
        NSLayoutConstraint.activate([
            mainStack.leadingAnchor.constraint(equalTo: content.leadingAnchor),
            mainStack.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            mainStack.topAnchor.constraint(equalTo: content.topAnchor),
            mainStack.bottomAnchor.constraint(equalTo: content.bottomAnchor),
            web.widthAnchor.constraint(equalTo: mainStack.widthAnchor),
            panel.leadingAnchor.constraint(equalTo: content.leadingAnchor),
            panel.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            panel.topAnchor.constraint(equalTo: content.topAnchor),
            panel.bottomAnchor.constraint(equalTo: content.bottomAnchor),
            stack.centerXAnchor.constraint(equalTo: panel.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: panel.centerYAnchor),
            stack.widthAnchor.constraint(lessThanOrEqualToConstant: 500)
        ])
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        begin()
    }

    private func makeMenu() {
        let menu = NSMenu()
        func submenu(_ title: String, items: [(String, Selector, String)]) {
            let item = NSMenuItem()
            menu.addItem(item)
            let sub = NSMenu(title: title)
            item.submenu = sub
            for (label, action, key) in items { sub.addItem(withTitle: label, action: action, keyEquivalent: key) }
        }
        submenu("Atelier MBSE", items: [
            ("Réglages de l’IA…", #selector(settings), ","),
            ("Masquer Atelier MBSE", #selector(NSApplication.hide(_:)), "h"),
            ("Quitter Atelier MBSE", #selector(NSApplication.terminate(_:)), "q")
        ])
        submenu("Accès rapide", items: [
            ("Mes analyses", #selector(home), "1"),
            ("Nouvelle analyse", #selector(newAnalysis), "n"),
            ("Mes exports", #selector(showExports), "e"),
            ("Dossier de l’atelier", #selector(showFolder), ""),
            ("Créer le raccourci sur le Bureau", #selector(desktopShortcut), "")
        ])
        submenu("Édition", items: [
            ("Annuler", Selector(("undo:")), "z"), ("Couper", #selector(NSText.cut(_:)), "x"),
            ("Copier", #selector(NSText.copy(_:)), "c"), ("Coller", #selector(NSText.paste(_:)), "v"),
            ("Tout sélectionner", #selector(NSText.selectAll(_:)), "a")
        ])
        submenu("Fenêtre", items: [
            ("Réduire", #selector(NSWindow.performMiniaturize(_:)), "m"),
            ("Fermer", #selector(NSWindow.performClose(_:)), "w")
        ])
        NSApp.mainMenu = menu
    }

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag { window.makeKeyAndOrderFront(nil) }
        return true
    }

    func applicationWillTerminate(_ notification: Notification) {
        quitting = true
        generation += 1
        health.invalidateAndCancel()
        transfers.invalidateAndCancel()
        if let process, process.isRunning { process.terminate() }
    }

    private func status(_ title: String, _ message: String, failed: Bool = false) {
        panel.isHidden = false
        headline.stringValue = title
        descriptionLabel.stringValue = message
        retry.isHidden = !failed
    }

    @objc private func begin() {
        guard !preparing else { return }
        generation += 1
        ready = false
        preparing = true
        status("Ouverture de l’atelier", "Préparation des dossiers et des outils inclus. Le premier démarrage peut prendre une minute…")
        let ticket = generation
        let destination = root
        let included = Bundle.main.resourceURL!.appendingPathComponent("Outils")
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            do {
                try files.createDirectory(at: destination, withIntermediateDirectories: true)
                let tools = destination.appendingPathComponent("Outils")
                try files.createDirectory(at: tools, withIntermediateDirectories: true)
                if files.fileExists(atPath: included.path) {
                    for source in try files.contentsOfDirectory(at: included, includingPropertiesForKeys: nil) {
                        let final = tools.appendingPathComponent(source.lastPathComponent)
                        if files.fileExists(atPath: final.path) { continue }
                        let temporary = tools.appendingPathComponent(".installation-" + UUID().uuidString)
                        do {
                            try files.copyItem(at: source, to: temporary)
                            try files.moveItem(at: temporary, to: final)
                        } catch {
                            try? files.removeItem(at: temporary)
                            throw error
                        }
                    }
                }
                DispatchQueue.main.async {
                    guard let self, !self.quitting, self.generation == ticket else { return }
                    self.preparing = false
                    self.desktopShortcut()
                    self.status("Ouverture de l’atelier", "Connexion au moteur d’analyse local…")
                    self.probe(ticket: ticket, deadline: Date().addingTimeInterval(65))
                }
            } catch {
                DispatchQueue.main.async {
                    guard let self, !self.quitting, self.generation == ticket else { return }
                    self.preparing = false
                    self.status("La préparation n’a pas abouti", error.localizedDescription, failed: true)
                }
            }
        }
    }

    private func navigate(_ fragment: String) {
        guard ready else { return }
        web.load(URLRequest(url: URL(string: origin.absoluteString + "/#" + fragment)!))
        window.makeKeyAndOrderFront(nil)
    }
    @objc private func home() { navigate("/") }
    @objc private func newAnalysis() { navigate("/nouvelle") }
    @objc private func settings() { navigate("/reglages") }
    @objc private func showFolder() { NSWorkspace.shared.open(root) }
    @objc private func showExports() {
        let folder = root.appendingPathComponent("Exports", isDirectory: true)
        try? files.createDirectory(at: folder, withIntermediateDirectories: true)
        NSWorkspace.shared.open(folder)
    }
    @objc private func desktopShortcut() {
        guard let desktop = files.urls(for: .desktopDirectory, in: .userDomainMask).first else { return }
        let link = desktop.appendingPathComponent("Atelier MBSE.app")
        // Un raccourci existant, même cassé, appartient à l'utilisateur : ne pas l'écraser.
        guard (try? link.resourceValues(forKeys: [.isSymbolicLinkKey])) == nil else { return }
        try? files.createSymbolicLink(at: link, withDestinationURL: Bundle.main.bundleURL)
    }

    private func probe(ticket: Int, deadline: Date) {
        guard !quitting, ticket == generation else { return }
        var request = URLRequest(url: origin.appendingPathComponent("api/health"),
                                 cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 1.5)
        request.httpMethod = "GET"
        health.dataTask(with: request) { [weak self] data, response, error in
            let object = data.flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [String: Any]
            let statusCode = (response as? HTTPURLResponse)?.statusCode
            let belongs = object?["app"] as? String == "pfe-mbse-studio"
            let versionMatches = object?["version"] as? String == engineVersion
            let reportedRoot = (object?["data_root"] as? String).map {
                URL(fileURLWithPath: $0).resolvingSymlinksInPath().standardizedFileURL.path
            }
            let answered = statusCode != nil
            let refused = (error as? URLError)?.code == .cannotConnectToHost
            DispatchQueue.main.async {
                guard let self, !self.quitting, self.generation == ticket else { return }
                let rootMatches = reportedRoot == self.root.resolvingSymlinksInPath().standardizedFileURL.path
                if belongs && versionMatches && rootMatches && object?["ready"] as? Bool == true && statusCode == 200 {
                    self.ready = true
                    self.web.load(URLRequest(url: origin))
                } else if answered && !belongs {
                    self.status("Le port local est occupé", "Une autre application répond sur le port 18741. Fermez-la avant de réessayer.", failed: true)
                } else if answered && (!versionMatches || !rootMatches) {
                    self.status("Une autre version de l’atelier est ouverte", "Fermez l’ancienne application Atelier MBSE, puis relancez celle-ci. Ses données resteront intactes.", failed: true)
                } else if Date() >= deadline {
                    self.status("Le moteur ne répond pas", "Vérifiez le journal dans Donnees/Journaux, puis réessayez.", failed: true)
                } else {
                    do {
                        if refused && self.process == nil { try self.launchEngine() }
                        DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) {
                            self.probe(ticket: ticket, deadline: deadline)
                        }
                    } catch { self.status("Le moteur n’a pas démarré", error.localizedDescription, failed: true) }
                }
            }
        }.resume()
    }

    private func launchEngine() throws {
        let app = root.appendingPathComponent("Application", isDirectory: true)
        let bundled = Bundle.main.resourceURL!.appendingPathComponent("Backend/AtelierEngine")
        let child = Process()
        if files.isExecutableFile(atPath: bundled.path) {
            child.executableURL = bundled
            child.arguments = ["--port", "18741"]
            // Le bootstrap PyInstaller appelle getcwd avant notre code. Un cwd situé sur le Bureau
            // peut rester bloqué par TCC ; les données sont déjà désignées explicitement par PFE_MBSE_ROOT.
            child.currentDirectoryURL = files.temporaryDirectory
        } else {
            child.executableURL = app.appendingPathComponent(".venv/bin/python")
            child.arguments = ["-m", "studio.server", "--port", "18741"]
            child.currentDirectoryURL = app
        }
        let inherited = ProcessInfo.processInfo.environment
        var env = inherited.filter { ["HOME", "TMPDIR", "USER", "LOGNAME", "LANG", "LC_ALL", "__CF_USER_TEXT_ENCODING"].contains($0.key) }
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
        env["PFE_MBSE_ROOT"] = root.path
        env["PYTHONNOUSERSITE"] = "1"
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONUTF8"] = "1"
        child.environment = env
        let folder = root.appendingPathComponent("Donnees/Journaux")
        try files.createDirectory(at: folder, withIntermediateDirectories: true)
        let log = folder.appendingPathComponent("atelier.log")
        if !files.fileExists(atPath: log.path) {
            files.createFile(atPath: log.path, contents: nil, attributes: [.posixPermissions: 0o600])
        }
        let logHandle = try FileHandle(forWritingTo: log)
        defer { try? logHandle.close() }
        try logHandle.seekToEnd()
        child.standardOutput = logHandle
        child.standardError = logHandle
        child.standardInput = FileHandle.nullDevice
        child.terminationHandler = { [weak self] stopped in
            DispatchQueue.main.async {
                guard let self, self.process === stopped, !self.quitting else { return }
                self.process = nil
                self.generation += 1
                self.ready = false
                self.status("Le moteur s’est arrêté", "Le journal de démarrage est disponible dans Donnees/Journaux/atelier.log.", failed: true)
            }
        }
        try child.run()
        process = child
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        if ready && isLocal(webView.url) { panel.isHidden = true }
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        let cause = error as NSError
        // WKWebView peut interrompre la navigation pour remettre le fichier au délégué de téléchargement.
        if cause.domain == NSURLErrorDomain && cause.code == NSURLErrorCancelled { return }
        if cause.domain == "WebKitErrorDomain" && cause.code == 102 { return }
        status("L’atelier n’a pas pu s’ouvrir", "Vérifiez que le moteur local est disponible, puis réessayez.", failed: true)
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { begin() }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        if isLocal(url) {
            if isArtifact(url) {
                decisionHandler(.cancel)
                if action.navigationType == .linkActivated && isLocal(action.sourceFrame.request.url) {
                    telecharger(url)
                }
                return
            }
            if action.shouldPerformDownload { decisionHandler(.cancel); return }
            if action.targetFrame == nil {
                decisionHandler(.cancel)
                if action.navigationType == .linkActivated { webView.load(action.request) }
                return
            }
            decisionHandler(.allow)
        } else {
            decisionHandler(.cancel)
            if action.navigationType == .linkActivated && isLocal(action.sourceFrame.request.url) &&
                ["https", "http"].contains(url.scheme ?? "") { NSWorkspace.shared.open(url) }
        }
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        guard isLocal(response.response.url) else { decisionHandler(.cancel); return }
        decisionHandler(!isArtifact(response.response.url) && response.canShowMIMEType ? .allow : .cancel)
    }

    private func telecharger(_ url: URL) {
        let dossier = root.appendingPathComponent("Exports", isDirectory: true)
        downloadMessage("Enregistrement du livrable…", url: nil)
        let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 60)
        transfers.downloadTask(with: request) { [weak self] temporaire, reponse, erreur in
            let message: String
            var destination: URL?
            do {
                if let erreur { throw erreur }
                guard let temporaire, let http = reponse as? HTTPURLResponse,
                      http.statusCode == 200, http.url == url, isArtifact(http.url) else {
                    throw URLError(.badServerResponse)
                }
                let fichier = try enregistrerLivrable(temporaire, proposition: http.suggestedFilename, dans: dossier)
                destination = fichier
                message = "Fichier enregistré · " + fichier.lastPathComponent
            } catch {
                message = "Enregistrement impossible · " + error.localizedDescription
            }
            let fichier = destination
            DispatchQueue.main.async { self?.downloadMessage(message, url: fichier) }
        }.resume()
    }

    private func downloadMessage(_ text: String, url: URL?) {
        latestDownload = url
        downloadLabel.stringValue = text
        reveal.isHidden = url == nil
        downloadBar.isHidden = false
    }

    @objc private func showDownload() {
        if let latestDownload { NSWorkspace.shared.activateFileViewerSelecting([latestDownload]) }
    }
    @objc private func hideDownloadBar() { downloadBar.isHidden = true }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        guard isLocal(frame.request.url) else { completionHandler(nil); return }
        let chooser = NSOpenPanel()
        chooser.allowsMultipleSelection = parameters.allowsMultipleSelection
        chooser.canChooseDirectories = parameters.allowsDirectories
        chooser.canChooseFiles = true
        chooser.beginSheetModal(for: window) { response in completionHandler(response == .OK ? chooser.urls : nil) }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        guard isLocal(frame.request.url) else { completionHandler(false); return }
        let dialog = NSAlert()
        dialog.messageText = message
        dialog.addButton(withTitle: "Confirmer")
        dialog.addButton(withTitle: "Annuler")
        dialog.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn) }
    }
}

@main
private enum Main {
    @MainActor static func main() {
        let app = NSApplication.shared
        let delegate = Atelier()
        app.setActivationPolicy(.regular)
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }
}
