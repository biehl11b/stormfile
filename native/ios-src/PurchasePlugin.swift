// StormFile: the one-time "unlock everything" purchase (Apple StoreKit 2). No account, no server: Apple's own receipt on
// the phone says whether the person owns the unlock. People who bought StormFile when it was a paid download keep
// everything (Apple's AppTransaction says which build they first got). Copyright (c) 2026 Coastline Code LLC.
import Foundation
import Capacitor
import StoreKit

@objc(PurchasePlugin)
public class PurchasePlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "PurchasePlugin"
    public let jsName = "Purchase"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "product", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "check", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "buy", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "restore", returnType: CAPPluginReturnPromise)
    ]
    // StormFile was a paid download through build 161. Anyone whose first copy is older than this build bought the app.
    static let firstFreeBuild = 162
    private var updates: Task<Void, Never>?

    override public func load() {
        // Purchases that finish later (Ask to Buy, a bank check) or on another device arrive here.
        updates = Task.detached { [weak self] in
            for await r in Transaction.updates {
                if case .verified(let t) = r { await t.finish(); self?.notifyListeners("owned", data: ["owned": t.revocationDate == nil]) }
            }
        }
        print("SF Purchase ready")
    }
    deinit { updates?.cancel() }

    private func id(_ call: CAPPluginCall) -> String? {
        guard let s = call.getString("id"), !s.isEmpty else { call.reject("No product"); return nil }
        return s
    }

    @objc func product(_ call: CAPPluginCall) {
        guard let pid = id(call) else { return }
        Task {
            do {
                guard let p = try await Product.products(for: [pid]).first else { call.reject("Not available"); return }
                call.resolve(["price": p.displayPrice, "title": p.displayName])
            } catch { call.reject("Not available") }
        }
    }

    private func owns(_ pid: String) async -> Bool {
        for await r in Transaction.currentEntitlements {
            if case .verified(let t) = r, t.productID == pid, t.revocationDate == nil { return true }
        }
        return false
    }

    private func boughtBefore() async -> Bool {
        if #available(iOS 16.0, *) {
            guard let r = try? await AppTransaction.shared, case .verified(let a) = r else { return false }
            // Only real App Store copies count (TestFlight and test copies always say "1.0").
            guard a.environment == .production, let first = Int(a.originalAppVersion) else { return false }
            return first < PurchasePlugin.firstFreeBuild
        }
        // Before iOS 16 the check isn't available; "Restore my purchase" still works for anyone who bought the unlock.
        return false
    }

    @objc func check(_ call: CAPPluginCall) {
        guard let pid = id(call) else { return }
        Task {
            if await owns(pid) { call.resolve(["owned": true, "how": "unlock"]); return }
            if await boughtBefore() { call.resolve(["owned": true, "how": "paid"]); return }
            call.resolve(["owned": false])
        }
    }

    @objc func buy(_ call: CAPPluginCall) {
        guard let pid = id(call) else { return }
        Task {
            do {
                guard let p = try await Product.products(for: [pid]).first else { call.reject("Not available"); return }
                switch try await p.purchase() {
                case .success(let r):
                    if case .verified(let t) = r { await t.finish(); call.resolve(["owned": true]) }
                    else { call.reject("The purchase couldn't be checked") }
                case .pending: call.resolve(["owned": false, "pending": true])
                case .userCancelled: call.resolve(["owned": false, "cancelled": true])
                @unknown default: call.resolve(["owned": false])
                }
            } catch { call.reject("The purchase didn't go through") }
        }
    }

    @objc func restore(_ call: CAPPluginCall) {
        guard let pid = id(call) else { return }
        Task {
            try? await AppStore.sync() // asks Apple for this Apple ID's purchases (may ask the person to sign in)
            if await owns(pid) { call.resolve(["owned": true, "how": "unlock"]); return }
            if await boughtBefore() { call.resolve(["owned": true, "how": "paid"]); return }
            call.resolve(["owned": false])
        }
    }
}
