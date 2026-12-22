import { EditorView } from "@codemirror/view";

/**
 * Counts typed and pasted characters, never what was typed.
 * Loaded only when the server says the student consented and is not under 18.
 */
export function createTypingSignals() {
  const counts = { typed: 0, pasted: 0 };
  const extension = EditorView.updateListener.of((update) => {
    for (const transaction of update.transactions) {
      const pasted = transaction.isUserEvent("input.paste") || transaction.isUserEvent("input.drop");
      if (!pasted && !transaction.isUserEvent("input")) continue;
      transaction.changes.iterChanges((_a, _b, _c, _d, inserted) => {
        counts[pasted ? "pasted" : "typed"] += inserted.length;
      });
    }
  });
  return { extension, counts };
}
