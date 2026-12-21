# Mobile App Store Readiness Checklist

Reference taxonomy and platform remediation rules for `mobile-app-readiness-auditor`. Covers React Native, Expo, Flutter, iOS (`Info.plist`), and Android (`AndroidManifest.xml`).

## Table of Contents

- [Severity Taxonomy](#severity-taxonomy)
- [Transport Security and Build Flags](#transport-security-and-build-flags)
- [Permissions and Privacy Descriptions](#permissions-and-privacy-descriptions)
- [Exported Android Components and Deep Links](#exported-android-components-and-deep-links)
- [Hardcoded Keys and Offline Resilience](#hardcoded-keys-and-offline-resilience)

## Severity Taxonomy

| Severity | Definition | Typical Examples | Default Handling |
| :--- | :--- | :--- | :--- |
| `CRITICAL` | Automatic App Store / Play Store rejection risks, insecure transport, or debug/credential leaks in release code. | `android:usesCleartextTraffic="true"`; `NSAllowsArbitraryLoads` set to `true`; `android:debuggable="true"`; empty or placeholder iOS `NS*UsageDescription` strings; non-localhost `http://` API endpoints in mobile code; hardcoded production key literals. | Verdict `BLOCKED`; must be fixed before store submission or release. |
| `MODERATE` | Over-privileged permissions or exposed platform components requiring hardening or store-review justification. | Dangerous Android permissions (`READ_CONTACTS`, `ACCESS_BACKGROUND_LOCATION`, `READ_SMS`, `RECORD_AUDIO`, `SYSTEM_ALERT_WINDOW`); exported Android `<activity>`, `<receiver>`, or `<service>` lacking `android:permission` (excluding launcher activities). | Verdict `NEEDS-FIXES`; remove unneeded entries or document store declarations and runtime guards. |
| `MINOR` | Release hygiene and maintainability improvements that reduce flakiness or policy friction. | Missing `android:autoVerify="true"` on `https` App Link `<intent-filter>`; unpinned `any` dependencies in `pubspec.yaml`; missing platform manifests in partial subdirectories. | Resolve during release polish. |

## Transport Security and Build Flags

- **Android cleartext traffic:** Set `android:usesCleartextTraffic="false"` (or omit it on API 28+ where HTTPS is default). If local development needs HTTP, confine it strictly to a debug-only `network_security_config.xml` scoped to `localhost` or `10.0.2.2`.
- **Android debuggable flag:** Never ship `android:debuggable="true"` in main or release manifests; allow the build toolchain to enable debugging only for debug build types.
- **iOS App Transport Security (ATS):** Keep `NSAllowsArbitraryLoads` unset or `false`. Use HTTPS/TLS 1.2+ for all backend endpoints rather than weakening ATS globally.
- **Non-localhost HTTP URLs:** Replace `http://` API base URLs with `https://`. Local simulator hosts (`localhost`, `127.0.0.1`, `10.0.2.2`, `[::1]`) are exempt during development checks.

## Permissions and Privacy Descriptions

- **iOS usage descriptions (`Info.plist` / Expo `app.json`):**
  - Every declared privacy key (`NSCameraUsageDescription`, `NSPhotoLibraryUsageDescription`, `NSLocationWhenInUseUsageDescription`, `NSLocationAlwaysAndWhenInUseUsageDescription`, `NSMicrophoneUsageDescription`, `NSContactsUsageDescription`, `NSUserTrackingUsageDescription`, `NSFaceIDUsageDescription`, `NSBluetoothAlwaysUsageDescription`, etc.) must contain a clear, non-empty, non-placeholder sentence describing why the feature needs access.
  - Never leave values empty (`""`), whitespace-only, or set to `TODO` / `TBD`.
- **Android dangerous permissions (`AndroidManifest.xml` / Expo `app.json`):**
  - Audit high-scrutiny grants (`READ_CONTACTS`, `ACCESS_BACKGROUND_LOCATION`, `READ_SMS`, `RECEIVE_SMS`, `SEND_SMS`, `READ_CALL_LOG`, `RECORD_AUDIO`, `SYSTEM_ALERT_WINDOW`).
  - Remove unused permissions added directly or pulled in transitively by SDKs (`tools:node="remove"`).
  - For legitimately required grants, include a prominent in-app disclosure before prompting and prepare the required Play Console declaration.

## Exported Android Components and Deep Links

- **Exported components:** Any `<activity>`, `<receiver>`, or `<service>` declaring `android:exported="true"` (except the main `LAUNCHER` activity) is reachable by other apps on the device.
  - Restrict internal components to `android:exported="false"`.
  - If external invocation is required, guard the component with `android:permission` and validate incoming `Intent` extras strictly.
- **Deep links (App Links / Universal Links):**
  - Verify `https` deep-link `<intent-filter>` blocks include `android:autoVerify="true"` and match a hosted Digital Asset Links file.
  - Validate deep-link paths, hosts, and query parameters against an allowlist before navigating or triggering state-changing actions.

## Hardcoded Keys and Offline Resilience

- **Production keys:** Do not embed private production keys or live service tokens directly in JavaScript, TypeScript, or Dart bundles; mobile binaries are easily decompiled. Proxy privileged requests through a backend API.
- **Offline error handling:** Ensure API fetch paths handle timeouts, DNS failures, and offline transitions without crashing or leaving infinite spinners. Provide clear retry states and preserve unsent user input where appropriate.
- **Flutter dependency pinning:** Avoid `any` version constraints in `pubspec.yaml` so release builds remain reproducible across environments.
