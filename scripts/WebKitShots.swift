// Draws the screenfuls of docs/engines.html with the WebKit of macOS, the engine Safari uses, in a window that is never on screen:
//     swiftc -o build/webkit_shots scripts/WebKitShots.swift
//     build/webkit_shots REPOSITORY OUT PLACE...        (places as `engine_check.py places` prints them)
import AppKit
import WebKit

let arguments = CommandLine.arguments
guard arguments.count > 3 else {
    FileHandle.standardError.write(Data("usage: webkit_shots REPOSITORY OUT PLACE...\n".utf8))
    exit(2)
}
let root = URL(fileURLWithPath: arguments[1], isDirectory: true), out = URL(fileURLWithPath: arguments[2], isDirectory: true)
try FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)

@MainActor
final class Shots: NSObject, WKNavigationDelegate {
    let window = NSWindow(contentRect: NSRect(x: -20000, y: -20000, width: 1100, height: 640), styleMask: .borderless, backing: .buffered, defer: false)
    let web = WKWebView(frame: NSRect(x: 0, y: 0, width: 1100, height: 640))
    let places = Array(arguments[3...])

    func start() {
        window.contentView = web
        window.orderBack(nil)
        web.navigationDelegate = self
        web.loadFileURL(root.appendingPathComponent("docs/engines.html"), allowingReadAccessTo: root)
    }

    func webView(_ web: WKWebView, didFinish navigation: WKNavigation!) {
        Task {
            do {
                for place in places { try await shoot(place) }
                exit(0)
            } catch {
                FileHandle.standardError.write(Data("\(error)\n".utf8))
                exit(1)
            }
        }
    }

    func shoot(_ place: String) async throws {
        // the squares are drawn last, and two frames later they are on screen
        _ = try await web.callAsyncJavaScript("""
            document.getElementById("sheet").replaceChildren();
            location.hash = place;
            const end = Date.now() + 10000;
            while (document.querySelectorAll("#sheet > i").length !== 4) {
              if (Date.now() > end) throw new Error(place + " was not finished in 10 seconds");
              await new Promise(done => setTimeout(done, 20));
            }
            """, arguments: ["place": place], in: nil, contentWorld: .page)
        let image = try await web.takeSnapshot(configuration: nil)
        guard let data = image.tiffRepresentation, let bitmap = NSBitmapImageRep(data: data), let png = bitmap.representation(using: .png, properties: [:]) else {
            throw CocoaError(.fileWriteUnknown)
        }
        try png.write(to: out.appendingPathComponent(place.replacingOccurrences(of: "/", with: "-") + ".png"))
    }
}

MainActor.assumeIsolated {
    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    let shots = Shots()
    shots.start()
    app.run()
}
