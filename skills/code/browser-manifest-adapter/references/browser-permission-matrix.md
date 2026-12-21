# Browser permission matrix

Primary sources checked 2026-12-21. Recheck for the target browser version and distribution channel.

| Target | Manifest and permissions | Verify |
|---|---|---|
| Chrome / current Chromium | MV3; MV2 has been phased out. Use narrow host permissions and content-script matches. | Inspect granted site access and actual content-script execution. |
| Firefox MV3 | `host_permissions` and content-script matches request site access; permissions can be revoked. Firefox 127 onward displays requested hosts during normal installation. | Check actual grants; test temporary installation separately, since it is a development path. |
| Firefox MV2 | Legacy host permissions use `permissions`; vendor documentation still describes distributing MV2 and MV3. | Verify version/channel support, actual granted access, signed-install behavior and migration rationale. Do not assume grants are permanent. |

Sources:

- [MDN host permissions](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/host_permissions)
- [MDN content scripts and permission requirements](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Content_scripts)
- [Firefox temporary installation and reload](https://extensionworkshop.com/documentation/develop/temporary-installation-in-firefox/)
- [Firefox distributing manifest versions](https://extensionworkshop.com/documentation/publish/distribute-manifest-versions/)
- [Chrome MV2 support timeline](https://developer.chrome.com/docs/extensions/develop/migrate/mv2-deprecation-timeline)

The observed missing injection after a temporary Firefox installation is a diagnostic case, not a universal rule. Check permissions, reload the extension and page, and test the signed build separately before selecting a compatibility workaround.
