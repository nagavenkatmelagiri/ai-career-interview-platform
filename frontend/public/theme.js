// Runs before the first paint, so a saved dark theme does not flash white.
// It is a separate file because the security policy does not allow scripts inside the page.
try {
  if (localStorage.getItem("theme") === "dark") document.documentElement.dataset.theme = "dark";
} catch {
  // Without storage the light theme is used.
}
