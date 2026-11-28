// StormFile: registers StormFile's own phone features (the declarations page reader) with Capacitor.
// Copyright (c) 2026 Coastline Code LLC.
import UIKit
import Capacitor

class MainViewController: CAPBridgeViewController {
    override open func capacitorDidLoad() {
        bridge?.registerPluginInstance(TextReaderPlugin())
    }
}
