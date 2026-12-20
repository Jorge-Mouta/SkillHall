# WCAG 2.2 A/AA Static Audit Reference

- **1.1.1 Non-text Content (A):** Every `<img>` requires an `alt` attribute (`alt=""` if decorative); icon-only controls need `aria-label` or visually hidden text.
- **1.3.1 Info and Relationships (A):** Every form control (`<input>`, `<select>`, `<textarea>`) needs an associated `<label for>` or `aria-label`; headings must not skip levels arbitrarily.
- **2.1.1 Keyboard (A):** Interactive actions must use native `<button>`/`<a href>` rather than clickable `<div>`/`<span>` without keyboard handlers.
- **2.4.7 Focus Visible (AA):** Never strip `outline: none` / `outline: 0` without providing a high-contrast `:focus-visible` indicator.
- **3.1.1 Language of Page (A):** `<html>` element must declare a valid `lang` attribute.
- **4.1.2 Name, Role, Value (A):** Custom widgets must expose accurate ARIA roles/states and never contradict native semantics.
