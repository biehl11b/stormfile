#!/usr/bin/env bash
set -euxo pipefail
# Apple requires apps uploaded from April 28, 2026 to be built with Xcode 26 or later.
XC=$(ls -d /Applications/Xcode_2[6-9]*.app 2>/dev/null | grep -vi beta | sort -V | tail -1 || true) # newest release Xcode (27 from Apple's April 2027 rule)
if [ -n "$XC" ]; then sudo xcode-select -s "$XC"; fi
node -v; xcodebuild -version
XV=$(xcodebuild -version 2>/dev/null | awk 'NR==1{print $2}' | cut -d. -f1)
if [ "$XV" -lt 26 ]; then echo "Xcode $XV is too old for the App Store (needs 26 or later)"; exit 1; fi
npm install --no-audit --no-fund --legacy-peer-deps $(cat plugins.txt)
npm ls --depth=0 || true
# Fail early if the app's code is too new for older phones (Google rejected KidArmor build 147 for this)
A=${RUNNER_TEMP:-/tmp}/syntax-check; npm install --prefix "$A" --no-audit --no-fund acorn@8.14.0 >/dev/null && node scripts/check-old-syntax.cjs "$A/node_modules/acorn"
node scripts/prepare-www.mjs
[ -d ios ] || npx cap add ios
node scripts/patch-native.mjs ios
# Add the privacy manifest to the Xcode project so it ships inside the app
gem install --user-install xcodeproj --no-document >/dev/null 2>&1 || gem install xcodeproj --no-document
export PATH="$(ruby -e 'print Gem.user_dir')/bin:$PATH"
ruby -e '
  require "xcodeproj"
  p = Xcodeproj::Project.open("ios/App/App.xcodeproj")
  t = p.targets.find { |x| x.name == "App" }
  g = p.main_group["App"]
  unless g.files.any? { |f| f.path == "PrivacyInfo.xcprivacy" }
    ref = g.new_reference("PrivacyInfo.xcprivacy")
    t.resources_build_phase.add_file_reference(ref)
    p.save
    puts "Privacy manifest added to the app"
  end
  ["TextReaderPlugin.swift", "PurchasePlugin.swift", "MainViewController.swift"].each do |n|
    unless g.files.any? { |f| f.path == n }
      t.source_build_phase.add_file_reference(g.new_reference(n)); puts "Added #{n} to the app"
    end
  end
  t.build_configurations.each { |c| c.build_settings["CODE_SIGN_ENTITLEMENTS"] = "App/App.entitlements" }
  p.save
  puts "Entitlements file set (age check)"'
npx capacitor-assets generate --ios --iconBackgroundColor '#0d2350' --splashBackgroundColor '#0d2350' --splashBackgroundColorDark '#091630' || echo "ICON STEP FAILED (using defaults)"
npx cap sync ios
# Register StormFile's own reader like any other plugin: `cap sync` lists the npm plugins only
python3 - <<'PY'
import json
p = "ios/App/App/capacitor.config.json"; c = json.load(open(p))
l = c.setdefault("packageClassList", [])
for n in ("TextReaderPlugin", "PurchasePlugin"):
    if n not in l: l.append(n)
json.dump(c, open(p, "w"), indent="\t"); print("Plugin list:", ", ".join(l))
PY
cd ios/App
if [ -d App.xcworkspace ]; then T=(-workspace App.xcworkspace); else T=(-project App.xcodeproj); fi
echo "${T[@]}" > ../../.xcode-target
xcodebuild "${T[@]}" -scheme App -configuration Debug -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO -quiet build
echo "IOS SIMULATOR BUILD OK"
# Run the declarations-page reader on a virtual iPhone with sample photos (stops the release if it reads them wrong)
bash ../../scripts/ci-ios-selftest.sh
