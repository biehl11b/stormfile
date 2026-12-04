// StormFile: reads the words on a photo of a declarations page, on the phone (Apple Vision, works offline).
// Nothing is uploaded. Returns each line with its place on the page (0-1, from the top left) so StormFile can put
// table rows back together. Copyright (c) 2026 Coastline Code LLC.
import Foundation
import Capacitor
import Vision
import UIKit
import WebKit

@objc(TextReaderPlugin)
public class TextReaderPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "TextReaderPlugin"
    public let jsName = "TextReader"
    public let pluginMethods: [CAPPluginMethod] = [CAPPluginMethod(name: "read", returnType: CAPPluginReturnPromise)]

    override public func load() {
        print("SF TextReader ready")
        #if DEBUG
        // Build check only (never in the App Store version): on the virtual iPhone, the build runs StormFile's own
        // declarations-page reader on sample photos and prints the result, so a broken reader is caught before release.
        if let js = ProcessInfo.processInfo.environment["SF_SELFTEST_JS"] {
            DispatchQueue.main.asyncAfter(deadline: .now() + 10) { [weak self] in
                guard let wv = self?.bridge?.webView else { print("SFTEST ERROR no web view"); fflush(stdout); return }
                wv.callAsyncJavaScript(js, arguments: [:], in: nil, in: .page) { result in
                    switch result {
                    case .success(let v): print("SFTEST RESULT \(v as? String ?? String(describing: v))")
                    case .failure(let e): print("SFTEST ERROR \(e.localizedDescription)")
                    }
                    fflush(stdout)
                }
            }
        }
        #endif
    }

    @objc func read(_ call: CAPPluginCall) {
        guard let s = call.getString("data"), let d = Data(base64Encoded: s, options: .ignoreUnknownCharacters),
              let img = UIImage(data: d), let cg = img.cgImage else { call.reject("That picture couldn't be opened"); return }
        let orient = CGImagePropertyOrientation(img.imageOrientation)
        DispatchQueue.global(qos: .userInitiated).async {
            let req = VNRecognizeTextRequest { r, err in
                if err != nil { call.reject("The words on that picture couldn't be read"); return }
                var lines: [[String: Any]] = []; var all: [String] = []
                for o in (r.results as? [VNRecognizedTextObservation]) ?? [] {
                    guard let t = o.topCandidates(1).first?.string else { continue }
                    let b = o.boundingBox // 0-1 from the bottom left
                    // how much the line leans (rise over run on the page, 0-1 both ways, down is +): StormFile straightens the page with it
                    let run = o.topRight.x - o.topLeft.x, slope = run > 0.0001 ? -(o.topRight.y - o.topLeft.y) / run : 0
                    lines.append(["text": t, "x": b.minX, "y": 1 - b.maxY, "w": b.width, "h": b.height, "s": slope]); all.append(t)
                }
                call.resolve(["text": all.joined(separator: "\n"), "lines": lines])
            }
            req.recognitionLevel = .accurate
            req.usesLanguageCorrection = true
            do { try VNImageRequestHandler(cgImage: cg, orientation: orient, options: [:]).perform([req]) }
            catch { call.reject("The words on that picture couldn't be read") }
        }
    }
}

extension CGImagePropertyOrientation {
    init(_ o: UIImage.Orientation) {
        switch o {
        case .up: self = .up; case .down: self = .down; case .left: self = .left; case .right: self = .right
        case .upMirrored: self = .upMirrored; case .downMirrored: self = .downMirrored
        case .leftMirrored: self = .leftMirrored; case .rightMirrored: self = .rightMirrored
        @unknown default: self = .up
        }
    }
}
