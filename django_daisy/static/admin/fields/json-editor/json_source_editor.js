(() => {
    "use strict";

    // Django admin and form media can both include the script on one page.
    if (document.documentElement.hasAttribute("data-json-source-editor-ready")) return;
    document.documentElement.setAttribute("data-json-source-editor-ready", "");

    function formatJSON(source) {
        // Parse for syntax only. Rewriting the parsed value would round large
        // integers and could change or discard other tokens supplied by the user.
        if (!source.trim()) return source;
        try {
            JSON.parse(source);
        } catch (error) {
            if (!(error instanceof SyntaxError)) throw error;
            return source;
        }

        let depth = 0;
        const line = () => "\n" + "  ".repeat(depth);
        return source.replace(
            /("(?:\\.|[^"\\])*")|(\{\s*\}|\[\s*\])|[{}\[\],:]|\s+/g,
            (token, string, empty) => {
                if (string) return string;
                if (empty) return empty[0] + empty[empty.length - 1];
                switch (token) {
                    case "{":
                    case "[":
                        depth += 1;
                        return token + line();
                    case "}":
                    case "]":
                        depth -= 1;
                        return line() + token;
                    case ",":
                        return token + line();
                    case ":":
                        return ": ";
                    default:
                        return "";
                }
            }
        );
    }

    const mounted = new WeakMap();
    const editorSelector = "[data-json-source-editor]";

    function editorsIn(node) {
        if (node instanceof Element && node.matches(editorSelector)) return [node];
        return node.querySelectorAll?.(editorSelector) || [];
    }

    async function enhance(root) {
        const host = root.querySelector("[data-json-editor-host]");
        const textarea = root.querySelector("textarea");
        const source = textarea || root.querySelector("[data-json-preview-value]");
        if (!host || !source || root.closest(".empty-form") || textarea?.name.includes("__prefix__") || mounted.has(root)) return;

        mounted.set(root, null);
        try {
            const { createEditor } = await import(root.dataset.jsonSourceEditor);
            if (!root.isConnected || !mounted.has(root)) return;
            if (textarea) textarea.value = formatJSON(textarea.value);
            mounted.set(root, createEditor(source, host));
            source.hidden = true;
            host.hidden = false;
        } catch (error) {
            mounted.delete(root);
            console.warn("Could not load the JSON editor.", error);
        }
    }

    function start() {
        for (const root of editorsIn(document)) enhance(root);
        const observer = new MutationObserver((records) => {
            for (const record of records) {
                for (const node of record.removedNodes) {
                    for (const root of editorsIn(node)) {
                        if (root.isConnected) continue;
                        mounted.get(root)?.destroy();
                        mounted.delete(root);
                    }
                }
                for (const node of record.addedNodes) {
                    for (const root of editorsIn(node)) enhance(root);
                }
            }
        });
        observer.observe(document.body, { childList: true, subtree: true });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", start, { once: true });
    } else {
        start();
    }

    document.addEventListener("reset", (event) => {
        window.setTimeout(() => {
            for (const root of editorsIn(event.target)) {
                const textarea = root.querySelector("textarea");
                if (textarea && mounted.get(root)) {
                    textarea.value = formatJSON(textarea.value);
                    textarea.dispatchEvent(new Event("input", { bubbles: true }));
                }
            }
        }, 0);
    });

    document.addEventListener("focusout", (event) => {
        const host = event.target.closest("[data-json-editor-host]");
        const next = event.relatedTarget;
        if (!host || host.contains(next)) return;
        // Leave the layout stable while the user clicks a submit button.
        if (next?.type === "submit" && next.form === host.closest("form")) return;

        const textarea = host.closest(editorSelector).querySelector("textarea");
        if (!textarea || textarea.readOnly || textarea.disabled) return;
        const formatted = formatJSON(textarea.value);
        if (textarea.value !== formatted) {
            textarea.value = formatted;
            textarea.dispatchEvent(new Event("input", { bubbles: true }));
        }
    });

    document.addEventListener("input", (event) => {
        if (!event.target.matches(`${editorSelector} textarea`)) return;
        const editor = event.target.closest(editorSelector);
        const error = editor.querySelector("[data-json-editor-error]");
        if (error) error.textContent = "";
    });
})();
