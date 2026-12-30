package com.coastlinecode.stormfile;

/* StormFile: the one-time "unlock everything" purchase (Google Play Billing). No account, no server: Google Play on the
   phone says whether the person owns the unlock. Copyright (c) 2026 Coastline Code LLC. */

import android.util.Log;
import com.android.billingclient.api.AcknowledgePurchaseParams;
import com.android.billingclient.api.BillingClient;
import com.android.billingclient.api.BillingClientStateListener;
import com.android.billingclient.api.BillingFlowParams;
import com.android.billingclient.api.BillingResult;
import com.android.billingclient.api.PendingPurchasesParams;
import com.android.billingclient.api.ProductDetails;
import com.android.billingclient.api.Purchase;
import com.android.billingclient.api.PurchasesUpdatedListener;
import com.android.billingclient.api.QueryProductDetailsParams;
import com.android.billingclient.api.QueryPurchasesParams;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@CapacitorPlugin(name = "Purchase")
public class PurchasePlugin extends Plugin implements PurchasesUpdatedListener {
    private BillingClient client;
    private PluginCall buying;          // the "Unlock" tap waiting for Google Play's answer
    private String buyingId;
    private final List<Runnable> waiting = new ArrayList<>();
    private boolean connecting = false;

    @Override
    public void load() {
        client = BillingClient.newBuilder(getContext())
            .setListener(this)
            .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
            .build();
        Log.i("SF_LIFE", "Purchase ready");
    }

    /* Runs the step once Google Play is connected; tells the page if it can't connect (old phone, no Play Store). */
    private void ready(PluginCall call, Runnable step) {
        if (client.isReady()) { step.run(); return; }
        waiting.add(() -> { if (client.isReady()) step.run(); else call.reject("Google Play isn't available"); });
        if (connecting) return;
        connecting = true;
        try {
            client.startConnection(new BillingClientStateListener() {
                @Override public void onBillingSetupFinished(BillingResult r) { connecting = false; flush(); }
                @Override public void onBillingServiceDisconnected() { connecting = false; flush(); }
            });
        } catch (Throwable t) { connecting = false; flush(); }
    }
    private void flush() {
        List<Runnable> l = new ArrayList<>(waiting); waiting.clear();
        for (Runnable r : l) { try { r.run(); } catch (Throwable t) { Log.w("SF_LIFE", "purchase step failed: " + t); } }
    }

    private void details(String id, PluginCall call, DetailsDone done) {
        QueryProductDetailsParams p = QueryProductDetailsParams.newBuilder().setProductList(Collections.singletonList(
            QueryProductDetailsParams.Product.newBuilder().setProductId(id).setProductType(BillingClient.ProductType.INAPP).build())).build();
        client.queryProductDetailsAsync(p, (r, result) -> {
            List<ProductDetails> list = result == null ? null : result.getProductDetailsList();
            if (r.getResponseCode() != BillingClient.BillingResponseCode.OK || list == null || list.isEmpty()) { call.reject("Not available"); return; }
            done.got(list.get(0));
        });
    }
    private interface DetailsDone { void got(ProductDetails d); }

    @PluginMethod
    public void product(PluginCall call) {
        String id = call.getString("id"); if (id == null) { call.reject("No product"); return; }
        ready(call, () -> details(id, call, d -> {
            JSObject o = new JSObject();
            ProductDetails.OneTimePurchaseOfferDetails one = d.getOneTimePurchaseOfferDetails();
            o.put("price", one != null ? one.getFormattedPrice() : "");
            o.put("title", d.getName());
            call.resolve(o);
        }));
    }

    private void owned(String id, PluginCall call) {
        client.queryPurchasesAsync(QueryPurchasesParams.newBuilder().setProductType(BillingClient.ProductType.INAPP).build(), (r, list) -> {
            if (r.getResponseCode() != BillingClient.BillingResponseCode.OK) { call.reject("Google Play didn't answer"); return; }
            boolean own = false, pending = false;
            for (Purchase p : list) {
                if (!p.getProducts().contains(id)) continue;
                if (p.getPurchaseState() == Purchase.PurchaseState.PURCHASED) { own = true; acknowledge(p); }
                else if (p.getPurchaseState() == Purchase.PurchaseState.PENDING) pending = true;
            }
            JSObject o = new JSObject(); o.put("owned", own); if (own) o.put("how", "unlock"); if (pending) o.put("pending", true);
            call.resolve(o);
        });
    }

    @PluginMethod
    public void check(PluginCall call) {
        String id = call.getString("id"); if (id == null) { call.reject("No product"); return; }
        ready(call, () -> owned(id, call));
    }

    @PluginMethod
    public void restore(PluginCall call) { check(call); }

    @PluginMethod
    public void buy(PluginCall call) {
        String id = call.getString("id"); if (id == null) { call.reject("No product"); return; }
        if (buying != null) { call.reject("A purchase is already open"); return; }
        ready(call, () -> details(id, call, d -> {
            BillingFlowParams f = BillingFlowParams.newBuilder().setProductDetailsParamsList(Collections.singletonList(
                BillingFlowParams.ProductDetailsParams.newBuilder().setProductDetails(d).build())).build();
            getActivity().runOnUiThread(() -> {
                call.setKeepAlive(true); buying = call; buyingId = id;
                BillingResult r = client.launchBillingFlow(getActivity(), f);
                if (r.getResponseCode() == BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED) { finishBuy(true, false, false); }
                else if (r.getResponseCode() != BillingClient.BillingResponseCode.OK) { buying = null; call.setKeepAlive(false); call.reject("The purchase didn't open"); }
            });
        }));
    }

    @Override
    public void onPurchasesUpdated(BillingResult r, List<Purchase> purchases) {
        int code = r.getResponseCode();
        boolean own = false, pending = false;
        if (code == BillingClient.BillingResponseCode.OK && purchases != null) {
            for (Purchase p : purchases) {
                if (buyingId != null && !p.getProducts().contains(buyingId)) continue;
                if (p.getPurchaseState() == Purchase.PurchaseState.PURCHASED) { own = true; acknowledge(p); }
                else if (p.getPurchaseState() == Purchase.PurchaseState.PENDING) pending = true;
            }
        }
        if (own) { JSObject o = new JSObject(); o.put("owned", true); notifyListeners("owned", o); }
        if (code == BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED) own = true;
        finishBuy(own, pending, code == BillingClient.BillingResponseCode.USER_CANCELED);
    }

    private void finishBuy(boolean own, boolean pending, boolean cancelled) {
        PluginCall c = buying; buying = null; buyingId = null;
        if (c == null) return;
        c.setKeepAlive(false);
        JSObject o = new JSObject(); o.put("owned", own); if (pending) o.put("pending", true); if (cancelled) o.put("cancelled", true);
        c.resolve(o);
    }

    /* Google refunds a purchase that isn't acknowledged within 3 days. */
    private void acknowledge(Purchase p) {
        if (p.isAcknowledged()) return;
        client.acknowledgePurchase(AcknowledgePurchaseParams.newBuilder().setPurchaseToken(p.getPurchaseToken()).build(),
            r -> Log.i("SF_LIFE", "purchase acknowledged: " + r.getResponseCode()));
    }
}
