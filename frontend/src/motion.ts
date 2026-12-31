import { flushSync } from "react-dom";

const prefersReducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export const scrollBehavior = (): ScrollBehavior => (prefersReducedMotion() ? "auto" : "smooth");

// Animates a change of screen (see "Screen change" in styles.css). Browsers without view
// transitions, and people who do not want motion, get the new screen right away.
export function changeScreen(update: () => void) {
  if (!("startViewTransition" in document) || prefersReducedMotion()) {
    update();
    return;
  }
  document.startViewTransition(() => flushSync(update));
}
