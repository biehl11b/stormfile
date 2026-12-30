// StormFile: the app's main screen (Capacitor). The declarations page reader is registered from the app's plugin list
// (ci-ios.sh adds it after `cap sync`); this is a backup in case that list didn't include it.
// Copyright (c) 2026 Coastline Code LLC.
import UIKit
import Capacitor

class MainViewController: CAPBridgeViewController {
    override open func capacitorDidLoad() {
        if bridge?.plugin(withName: "TextReader") == nil { bridge?.registerPluginInstance(TextReaderPlugin()) }
        if bridge?.plugin(withName: "Purchase") == nil { bridge?.registerPluginInstance(PurchasePlugin()) }
        print("SF main screen loaded")
    }
}
