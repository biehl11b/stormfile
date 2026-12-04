// StormFile: registers StormFile's own phone features (the declarations page reader) with Capacitor.
// Copyright (c) 2026 Coastline Code LLC.
import UIKit
import Capacitor
import WebKit

class MainViewController: CAPBridgeViewController {
    override open func capacitorDidLoad() {
        bridge?.registerPluginInstance(TextReaderPlugin())
    }

    #if DEBUG
    // Build check only (never in the App Store version): on the virtual iPhone, the build runs StormFile's own
    // declarations-page reader on sample photos and prints the result, so a broken reader is caught before release.
    private var selfTestStarted = false
    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        guard !selfTestStarted, let js = ProcessInfo.processInfo.environment["SF_SELFTEST_JS"] else { return }
        selfTestStarted = true
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { [weak self] in
            self?.webView?.callAsyncJavaScript(js, arguments: [:], in: nil, in: .page) { result in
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
