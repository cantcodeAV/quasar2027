"use client";

import { javascript } from "@codemirror/lang-javascript";
import { python } from "@codemirror/lang-python";
import { PostgreSQL, sql } from "@codemirror/lang-sql";
import { EditorView } from "@codemirror/view";
import CodeMirror, { type Extension } from "@uiw/react-codemirror";
import { useMemo } from "react";

const languages = { sql: () => sql({ dialect: PostgreSQL }), python, javascript };

export default function CodeEditor({ value, onChange, language, label, readOnly, height = "22rem", extra }: {
  value: string; onChange: (value: string) => void; language: keyof typeof languages; label: string; readOnly?: boolean; height?: string; extra?: Extension;
}) {
  const extensions = useMemo(
    () => [languages[language](), EditorView.lineWrapping, EditorView.contentAttributes.of({ "aria-label": label }), ...(extra ? [extra] : [])],
    [language, label, extra],
  );
  // Tab is left alone so keyboard users can move out of the editor.
  return <CodeMirror value={value} onChange={onChange} extensions={extensions} theme="dark" height={height} readOnly={readOnly} indentWithTab={false} className="overflow-hidden rounded-lg border border-edge text-sm" />;
}
