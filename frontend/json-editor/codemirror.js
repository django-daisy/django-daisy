import { basicSetup, EditorView } from "codemirror";
import { json, jsonParseLinter } from "@codemirror/lang-json";
import { HighlightStyle, syntaxHighlighting } from "@codemirror/language";
import { linter, lintGutter } from "@codemirror/lint";
import { EditorState } from "@codemirror/state";
import { tags } from "@lezer/highlight";

const theme = EditorView.theme({
    "&": {
        border: "1px solid var(--color-base-300, #d4d4d8)",
        borderRadius: "var(--radius-field, .375rem)",
        backgroundColor: "var(--color-base-100, white)",
        color: "var(--color-base-content, #18181b)",
        fontSize: ".875rem",
        direction: "ltr",
    },
    "&.cm-focused": {
        outline: "2px solid var(--color-primary, #3b82f6) !important",
        outlineOffset: "1px",
    },
    ".cm-scroller": { minHeight: "6rem", maxHeight: "24rem", overflow: "auto" },
    ".cm-content": { padding: ".5rem 0" },
    ".cm-gutters, .cm-panels": {
        backgroundColor: "var(--color-base-200, #f4f4f5)",
        color: "var(--color-base-content, #3f3f46)",
        borderColor: "var(--color-base-300, #d4d4d8)",
    },
    ".cm-activeLine, .cm-activeLineGutter": {
        backgroundColor: "color-mix(in srgb, var(--color-base-content, #18181b) 7%, transparent)",
    },
    ".cm-cursor": { borderLeftColor: "var(--color-base-content, #18181b)" },
});

const highlighting = syntaxHighlighting(HighlightStyle.define([
    { tag: tags.propertyName, color: "light-dark(#174b9b, #90c2ff)" },
    { tag: tags.string, color: "light-dark(#166534, #86efac)" },
    { tag: tags.number, color: "light-dark(#9a3412, #fdba74)" },
    { tag: [tags.bool, tags.null], color: "light-dark(#7e22ce, #d8b4fe)" },
]));

export function createEditor(source, host) {
    const textarea = source instanceof HTMLTextAreaElement ? source : null;
    const readOnly = !textarea || textarea.readOnly || textarea.disabled;
    const labels = Array.from(textarea?.labels || []);
    const contentAttrs = { spellcheck: "false" };
    if (labels.length) {
        contentAttrs["aria-labelledby"] = labels.map((label, index) => {
            label.id ||= `${textarea.id}-editor-label-${index}`;
            return label.id;
        }).join(" ");
    } else {
        contentAttrs["aria-label"] = source.getAttribute("aria-label") || textarea?.name;
    }
    for (const attr of ["aria-describedby", "aria-invalid"]) {
        if (source.hasAttribute(attr)) contentAttrs[attr] = source.getAttribute(attr);
    }
    if (readOnly) {
        contentAttrs["aria-readonly"] = "true";
        contentAttrs.tabindex = "0";
    } else if (textarea.required) {
        contentAttrs["aria-required"] = "true";
    }

    const parseLint = jsonParseLinter();
    const editor = new EditorView({
        parent: host,
        doc: textarea ? textarea.value : source.textContent,
        extensions: [
            basicSetup,
            json(),
            highlighting,
            theme,
            EditorView.lineWrapping,
            EditorView.contentAttributes.of(contentAttrs),
            readOnly ? [
                EditorState.readOnly.of(true),
                EditorView.editable.of(false),
            ] : [
                linter((view) => view.state.doc.toString().trim() ? parseLint(view) : []),
                lintGutter(),
                EditorView.updateListener.of((update) => {
                    if (!update.docChanged) return;
                    const value = update.state.doc.toString();
                    if (textarea.value !== value) {
                        textarea.value = value;
                        textarea.dispatchEvent(new Event("input", { bubbles: true }));
                    }
                }),
            ],
        ],
    });

    const listeners = new AbortController();
    const options = { signal: listeners.signal };
    textarea?.addEventListener("input", () => {
        if (editor.state.doc.toString() !== textarea.value) {
            editor.dispatch({
                changes: { from: 0, to: editor.state.doc.length, insert: textarea.value },
            });
        }
    }, options);
    textarea?.addEventListener("click", () => editor.focus(), options);
    if (!readOnly) {
        textarea.addEventListener("invalid", (event) => {
            event.preventDefault();
            editor.focus();
            host.parentElement.querySelector("[data-json-editor-error]").textContent = textarea.validationMessage;
        }, options);
    }
    return {
        destroy() {
            listeners.abort();
            editor.destroy();
        },
    };
}
