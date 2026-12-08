import { loader } from "@monaco-editor/react";

// Serve the editor from our own origin (copied by scripts/copy-monaco.mjs).
loader.config({ paths: { vs: "/monaco/vs" } });

export const THEME = "doppel-paper";

/** Calm light theme in the forensic-report palette. */
export function defineTheme(monaco: typeof import("monaco-editor")) {
  monaco.editor.defineTheme(THEME, {
    base: "vs",
    inherit: true,
    rules: [
      { token: "comment", foreground: "6B7280", fontStyle: "italic" },
      { token: "keyword", foreground: "1B1F24", fontStyle: "bold" },
      { token: "string", foreground: "7C5E10" },
      { token: "number", foreground: "7C5E10" },
      { token: "type", foreground: "374151" },
    ],
    colors: {
      "editor.background": "#FFFFFF",
      "editor.foreground": "#1B1F24",
      "editorLineNumber.foreground": "#9CA3AF",
      "editorLineNumber.activeForeground": "#1B1F24",
      "editor.lineHighlightBackground": "#00000000",
      "editor.lineHighlightBorder": "#00000000",
      "editor.selectionBackground": "#E5E2DC",
      "editorGutter.background": "#FBFAF7",
      "scrollbarSlider.background": "#E5E2DC99",
      "scrollbarSlider.hoverBackground": "#6B728055",
    },
  });
}
