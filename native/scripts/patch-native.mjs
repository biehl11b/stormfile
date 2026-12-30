// Adds permission explanations, privacy settings and app settings to the generated iPhone and Android projects.
import fs from "fs"; import path from "path"; import { fileURLToPath } from "url";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const which = process.argv[2];
function patchIOS() {
  const f = path.join(root, "ios/App/App/Info.plist"); let s = fs.readFileSync(f, "utf8");
  const add = (key, xml) => { if (!s.includes(`<key>${key}</key>`)) s = s.replace(/<\/dict>\s*<\/plist>\s*$/, `\t<key>${key}</key>\n\t${xml}\n</dict>\n</plist>\n`); };
  const str = v => `<string>${v}</string>`;
  add("NSCameraUsageDescription", str("Take photos of your rooms, belongings, receipts and damage. Photos stay on your phone."));
  add("NSPhotoLibraryUsageDescription", str("Add photos of your home, belongings and receipts that are already on your phone. They stay on your phone."));
  add("NSPhotoLibraryAddUsageDescription", str("Save files you choose to share from StormFile."));
  add("NSLocationWhenInUseUsageDescription", str("Adds where each photo was taken to that photo's record, to show it was taken at your property. The location stays on your phone."));
  add("NSFaceIDUsageDescription", str("Use Face ID to unlock your StormFile records."));
  // StormFile adds renewal, follow-up and storm season reminders. It never reads your calendar.
  add("NSCalendarsWriteOnlyAccessUsageDescription", str("StormFile adds the renewal, claim follow-up and storm season reminders you choose to your calendar. It doesn't read your calendar."));
  add("NSCalendarsUsageDescription", str("StormFile adds the renewal, claim follow-up and storm season reminders you choose to your calendar. It doesn't read your calendar."));
  // The calendar plugin's code can also ask for full calendar and Reminders access. StormFile never asks for them,
  // but Apple's upload check requires the text anyway.
  add("NSCalendarsFullAccessUsageDescription", str("StormFile adds the renewal, claim follow-up and storm season reminders you choose to your calendar. It doesn't read your calendar."));
  add("NSRemindersUsageDescription", str("StormFile doesn't use Reminders."));
  add("NSRemindersFullAccessUsageDescription", str("StormFile doesn't use Reminders."));
  add("ITSAppUsesNonExemptEncryption", "<false/>");
  // StormFile is in English and Spanish; this lets the App Store list both languages.
  add("CFBundleLocalizations", "<array><string>en</string><string>es</string></array>");
  fs.writeFileSync(f, s); console.log("iOS Info.plist patched");
  // Age check (Declared Age Range): required by Texas law now and other states in 2027. Needs this entitlement.
  const ent = path.join(root, "ios/App/App/App.entitlements");
  let e = fs.existsSync(ent) ? fs.readFileSync(ent, "utf8") : `<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0">\n<dict>\n</dict>\n</plist>\n`;
  if (!e.includes("com.apple.developer.declared-age-range")) e = e.replace(/<dict>/, "<dict>\n\t<key>com.apple.developer.declared-age-range</key>\n\t<true/>");
  fs.writeFileSync(ent, e);
  // iPhone only (it still runs on iPad in iPhone mode). Avoids needing iPad screenshots and iPad review.
  const pbx = path.join(root, "ios/App/App.xcodeproj/project.pbxproj"); let p = fs.readFileSync(pbx, "utf8");
  p = p.replace(/TARGETED_DEVICE_FAMILY = "1,2";/g, "TARGETED_DEVICE_FAMILY = 1;"); fs.writeFileSync(pbx, p);
  // StormFile's own phone features: the declarations page reader (Apple Vision, on the phone). ci-ios.sh adds the files
  // to the Xcode project; the app's first screen uses MainViewController so the reader is registered.
  for (const f of ["TextReaderPlugin.swift", "PurchasePlugin.swift", "MainViewController.swift"]) fs.copyFileSync(path.join(root, "ios-src", f), path.join(root, "ios/App/App", f));
  const sb = path.join(root, "ios/App/App/Base.lproj/Main.storyboard"); let b = fs.readFileSync(sb, "utf8");
  if (!b.includes('customClass="MainViewController"')) {
    b = b.replace(/customClass="CAPBridgeViewController"\s+customModule="Capacitor"/, 'customClass="MainViewController" customModule="App" customModuleProvider="target"');
    if (!b.includes('customClass="MainViewController"')) throw new Error("Couldn't set the first screen to MainViewController:\n" + b);
    fs.writeFileSync(sb, b);
  }
  // Privacy manifest (Apple requires one): no tracking, no data collected, and the system APIs the app's plugins use.
  fs.writeFileSync(path.join(root, "ios/App/App/PrivacyInfo.xcprivacy"), `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>NSPrivacyTracking</key><false/>
	<key>NSPrivacyTrackingDomains</key><array/>
	<key>NSPrivacyCollectedDataTypes</key><array/>
	<key>NSPrivacyAccessedAPITypes</key>
	<array>
		<dict><key>NSPrivacyAccessedAPIType</key><string>NSPrivacyAccessedAPICategoryUserDefaults</string><key>NSPrivacyAccessedAPITypeReasons</key><array><string>CA92.1</string></array></dict>
		<dict><key>NSPrivacyAccessedAPIType</key><string>NSPrivacyAccessedAPICategoryFileTimestamp</string><key>NSPrivacyAccessedAPITypeReasons</key><array><string>C617.1</string></array></dict>
	</array>
</dict>
</plist>
`);
}
function patchAndroid() {
  const f = path.join(root, "android/app/src/main/AndroidManifest.xml"); let s = fs.readFileSync(f, "utf8");
  const perms = ["CAMERA", "USE_BIOMETRIC", "ACCESS_COARSE_LOCATION", "ACCESS_FINE_LOCATION", "WRITE_CALENDAR", "READ_CALENDAR"];
  const permXml = perms.filter(p => !s.includes(`android.permission.${p}"`)).map(p => `    <uses-permission android:name="android.permission.${p}" />`).join("\n");
  s = s.replace(/<\/manifest>\s*$/, `${permXml}\n</manifest>\n`);
  // Keep records out of Google cloud backups and phone-to-phone transfers (people use StormFile's own locked backup).
  s = s.replace(/android:allowBackup="true"/, 'android:allowBackup="false"');
  if (!s.includes("android:allowBackup=")) s = s.replace("<application", '<application android:allowBackup="false"');
  if (!s.includes("android:dataExtractionRules=")) s = s.replace("<application", '<application android:dataExtractionRules="@xml/data_extraction_rules" android:fullBackupContent="false"');
  const xmlDir = path.join(root, "android/app/src/main/res/xml"); fs.mkdirSync(xmlDir, { recursive: true });
  fs.writeFileSync(path.join(xmlDir, "data_extraction_rules.xml"), `<?xml version="1.0" encoding="utf-8"?>\n<data-extraction-rules>\n  <cloud-backup><exclude domain="root" path="." /><exclude domain="database" path="." /><exclude domain="sharedpref" path="." /><exclude domain="file" path="." /><exclude domain="external" path="." /></cloud-backup>\n  <device-transfer><exclude domain="root" path="." /><exclude domain="database" path="." /><exclude domain="sharedpref" path="." /><exclude domain="file" path="." /><exclude domain="external" path="." /></device-transfer>\n</data-extraction-rules>\n`);
  // Start the phone's web viewer before the first screen (see android-src/StormFileApp.java; learned from KidArmor)
  if (!s.includes('android:name=".StormFileApp"')) s = s.replace("<application", '<application android:name=".StormFileApp"');
  // Keep the screen running through any settings change (text size, dark mode, language, rotation, a second screen)
  // instead of restarting it; a restart during start-up left KidArmor's page blank.
  const CFG = "orientation|keyboardHidden|keyboard|screenSize|smallestScreenSize|screenLayout|locale|layoutDirection|uiMode|navigation|density|fontScale|touchscreen|mcc|mnc|colorMode|fontWeightAdjustment|grammaticalGender";
  s = s.replace(/<activity\b[^>]*>/g, tag => {
    if (!/android:name="[^"]*MainActivity"/.test(tag)) return tag;
    return /android:configChanges=/.test(tag) ? tag.replace(/android:configChanges="[^"]*"/, `android:configChanges="${CFG}"`) : tag.replace("<activity", `<activity android:configChanges="${CFG}"`);
  });
  if (!s.includes(`android:configChanges="${CFG}"`)) throw new Error("Couldn't set configChanges on MainActivity");
  fs.writeFileSync(f, s); console.log("Android manifest patched");
  const javaDir = path.join(root, "android/app/src/main/java/com/coastlinecode/stormfile");
  fs.copyFileSync(path.join(root, "android-src/StormFileApp.java"), path.join(javaDir, "StormFileApp.java"));
  // The declarations page reader (Google ML Kit text recognition, bundled model: works offline and supports 16 KB pages)
  fs.copyFileSync(path.join(root, "android-src/TextReaderPlugin.java"), path.join(javaDir, "TextReaderPlugin.java"));
  // The one-time unlock purchase (Google Play Billing; Play requires Billing Library 8 or newer)
  fs.copyFileSync(path.join(root, "android-src/PurchasePlugin.java"), path.join(javaDir, "PurchasePlugin.java"));
  const gr = path.join(root, "android/app/build.gradle"); let g = fs.readFileSync(gr, "utf8");
  if (!g.includes("com.google.mlkit:text-recognition")) {
    g = g.replace(/dependencies\s*\{/, "dependencies {\n    implementation 'com.google.mlkit:text-recognition:16.0.1'\n    implementation 'androidx.exifinterface:exifinterface:1.3.7'\n    implementation 'com.android.billingclient:billing:8.0.0'");
    if (!g.includes("com.google.mlkit:text-recognition")) throw new Error("Couldn't add ML Kit to build.gradle");
    fs.writeFileSync(gr, g);
  }
  // Google Play asks for optimized (shrunk and obfuscated) code in the store version (R8). Capacitor's own rules keep
  // every plugin; StormFile's own classes are kept too, and line numbers stay so crash reports still read clearly.
  // The bundle carries the mapping file, so Play can turn crash reports back into readable names.
  g = fs.readFileSync(gr, "utf8");
  if (!/release\s*\{[^}]*minifyEnabled true/.test(g)) {
    g = g.replace(/(release\s*\{[^}]*?)minifyEnabled false/, "$1minifyEnabled true")
         .replace("getDefaultProguardFile('proguard-android.txt')", "getDefaultProguardFile('proguard-android-optimize.txt')");
    if (!/release\s*\{[^}]*minifyEnabled true/.test(g) || !g.includes("proguard-android-optimize.txt")) throw new Error("Couldn't turn on code optimization in build.gradle:\n" + g);
    fs.writeFileSync(gr, g);
  }
  const pr = path.join(root, "android/app/proguard-rules.pro");
  const rules = "\n# StormFile\n-keep class com.coastlinecode.stormfile.** { *; }\n-keepattributes SourceFile,LineNumberTable,*Annotation*,Signature,InnerClasses,EnclosingMethod\n-renamesourcefileattribute SourceFile\n-keepclassmembers class * { @android.webkit.JavascriptInterface <methods>; }\n";
  const cur = fs.existsSync(pr) ? fs.readFileSync(pr, "utf8") : "";
  if (!cur.includes("# StormFile")) fs.writeFileSync(pr, cur + rules);
  console.log("Android store version: code optimization (R8) on");
  // SF_LIFE lines show in the phone log even in the store version, so a start-up problem can be traced.
  const ma = path.join(javaDir, "MainActivity.java"); let m = fs.readFileSync(ma, "utf8");
  if (!m.includes("SF_LIFE")) {
    m = m.replace(/(package [^;]+;)/, "$1\nimport android.os.Bundle;\nimport android.os.Handler;\nimport android.os.Looper;\nimport android.util.Log;\nimport android.content.res.Configuration;");
    m = m.replace(/public class MainActivity extends BridgeActivity\s*\{\s*\}/, `public class MainActivity extends BridgeActivity {
    private static int retries = 0;
    @Override
    public void onCreate(Bundle savedInstanceState) {
        Log.i("SF_LIFE", "onCreate restored=" + (savedInstanceState != null));
        registerPlugin(TextReaderPlugin.class); // StormFile's declarations page reader\n        registerPlugin(PurchasePlugin.class); // the one-time unlock purchase
        // If Android restarted the screen, start it fresh: StormFile keeps everything in its own storage. Nothing is lost.
        super.onCreate(null);
        // Android 10 (WebView 74) restarts the screen the very first time the web viewer is used, and the restarted
        // screen can fail to build its web view, leaving it blank (seen in StormFile's store test). Try again shortly.
        if (getBridge() == null && retries < 3) {
            retries++;
            Log.w("SF_LIFE", "screen didn't start; trying again (" + retries + ")");
            new Handler(Looper.getMainLooper()).postDelayed(() -> { if (!isFinishing() && !isDestroyed()) recreate(); }, 800);
        } else if (getBridge() != null) {
            Log.i("SF_LIFE", "screen started");
        }
    }
    @Override
    public void onConfigurationChanged(Configuration c) {
        Log.i("SF_LIFE", "configuration changed (handled, no restart)");
        super.onConfigurationChanged(c);
    }
    @Override
    public void onDestroy() {
        Log.i("SF_LIFE", "onDestroy finishing=" + isFinishing() + " changingConfig=" + isChangingConfigurations());
        super.onDestroy();
    }
}`);
    if (!m.includes("SF_LIFE")) throw new Error("Couldn't add start-up logging to MainActivity:\n" + m);
    fs.writeFileSync(ma, m);
  }
}
if (which === "ios" || which === "all") patchIOS();
if (which === "android" || which === "all") patchAndroid();
