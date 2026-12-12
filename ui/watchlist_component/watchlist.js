"use strict";

const STORAGE_KEY = "portfolio-ai.watchlist";
const LIMIT = 50;
const SYMBOL = /^[A-Z0-9][A-Z0-9&_-]{0,29}\.(NS|BO)$/;

function cleanSymbols(value) {
    if (!Array.isArray(value)) return [];
    const unique = new Set();
    for (const item of value) {
        if (typeof item !== "string") continue;
        const symbol = item.trim().toUpperCase();
        if (SYMBOL.test(symbol)) unique.add(symbol);
        if (unique.size === LIMIT) break;
    }
    return Array.from(unique);
}

class WatchlistStore {
    constructor(storage, fallback = null) {
        this.storage = storage;
        const temporary = cleanSymbols(fallback);
        this.symbols = temporary;
        this.persistent = !!storage;
        this.reload();
        if (this.persistent) this.save();
        if (!this.persistent && Array.isArray(fallback)) this.symbols = temporary;
    }

    reload() {
        if (!this.persistent) return;
        try {
            const raw = this.storage.getItem(STORAGE_KEY);
            this.symbols = cleanSymbols(raw === null ? [] : JSON.parse(raw));
        } catch (error) {
            if (error instanceof SyntaxError) this.symbols = [];
            else this.persistent = false;
        }
    }

    save() {
        if (!this.persistent) return;
        try {
            this.storage.setItem(STORAGE_KEY, JSON.stringify(this.symbols));
        } catch {
            this.persistent = false;
        }
    }

    toggle(symbol) {
        this.reload();
        if (!SYMBOL.test(symbol)) return false;
        if (this.symbols.includes(symbol)) this.symbols = this.symbols.filter(item => item !== symbol);
        else if (this.symbols.length < LIMIT) this.symbols.push(symbol);
        else return false;
        this.save();
        return true;
    }

    remove(symbol) {
        this.reload();
        this.symbols = this.symbols.filter(item => item !== symbol);
        this.save();
    }
}

if (typeof module !== "undefined") module.exports = { WatchlistStore, cleanSymbols, LIMIT, STORAGE_KEY };

if (typeof window !== "undefined") {
    const root = document.getElementById("watchlist");
    let store, args;
    let lastSync = "";
    let status = "";
    const post = (type, data = {}) => window.parent.postMessage({isStreamlitMessage: true, type, ...data}, "*");
    const send = value => post("streamlit:setComponentValue", {value, dataType: "json"});

    function sync() {
        if (args.mode !== "list" && store.persistent) return;
        const value = {kind: "sync", symbols: store.symbols, temporary: !store.persistent};
        const fingerprint = JSON.stringify(value);
        if (fingerprint !== lastSync) {
            lastSync = fingerprint;
            send(value);
        }
    }

    function node(tag, text, className) {
        const element = document.createElement(tag);
        if (text) element.textContent = text;
        if (className) element.className = className;
        return element;
    }

    function button(text, callback, label) {
        const element = node("button", text);
        element.type = "button";
        if (label) element.setAttribute("aria-label", label);
        element.addEventListener("click", callback);
        return element;
    }

    function openStock(symbol) {
        send({kind: "open", symbol, id: String(Date.now()) + Math.random()});
    }

    function render() {
        root.replaceChildren();
        const warning = !store.persistent ? "Browser storage is unavailable. Watchlist changes won’t persist. " : "";
        const notice = node("p", (warning + status).trim(), "notice");
        notice.setAttribute("role", "status");
        root.append(notice);

        if (args.mode === "star") {
            const symbol = args.symbol;
            const saved = store.symbols.includes(symbol);
            const stock = node("div", "", "stock");
            const name = node("div", "", "stock-name");
            name.append(node("div", symbol.replace(/\.NS$/, ""), "ticker"));
            name.append(node("div", args.name, "company"));
            const star = button(saved ? "★ Saved" : "☆ Save to watchlist", () => {
                status = store.toggle(symbol) ? "" : "Watchlist limit reached (50 stocks). Remove one to make room.";
                render();
                root.querySelector("button").focus({preventScroll: true});
                sync();
            }, saved ? `Remove ${symbol} from watchlist` : `Save ${symbol} to watchlist`);
            star.setAttribute("aria-pressed", String(saved));
            stock.append(name, star);
            root.append(stock);
        } else if (!store.symbols.length) {
            root.append(node("h2", "Your watchlist is empty"));
            root.append(node("p", "Find a stock and select its star to save it here."));
            root.append(button("Go to stock search", () => openStock(null)));
        } else {
            const list = node("ul");
            for (const symbol of store.symbols) {
                const row = node("li", "", "row");
                const name = node("div", "", "row-name");
                name.append(node("div", symbol.replace(/\.NS$/, ""), "ticker"));
                const company = args.names[symbol] || (Object.hasOwn(args.names, symbol)
                    ? "Company name unavailable" : "Looking up company name…");
                name.append(node("div", company, "company"));
                const actions = node("div", "", "actions");
                actions.append(button("Open details", () => openStock(symbol), `Open details for ${symbol}`));
                actions.append(button("Remove", () => {
                    store.remove(symbol);
                    render();
                    root.querySelector("button")?.focus({preventScroll: true});
                    sync();
                }, `Remove ${symbol} from watchlist`));
                row.append(name, actions);
                list.append(row);
            }
            root.append(list);
        }
    }

    window.addEventListener("message", event => {
        if (event.source !== window.parent || event.data?.type !== "streamlit:render") return;
        args = event.data.args;
        document.documentElement.dataset.portfolioTheme = args.palette === "dark" ? "dark" : "light";
        if (!store) {
            let storage;
            try { storage = window.localStorage; } catch { storage = null; }
            store = new WatchlistStore(storage, args.fallback);
        }
        render();
        sync();
    });
    window.addEventListener("storage", event => {
        if (args && (event.key === STORAGE_KEY || event.key === null)) {
            store.reload();
            status = "";
            render();
            sync();
        }
    });
    new ResizeObserver(() => post("streamlit:setFrameHeight", {height: root.offsetHeight})).observe(root);
    post("streamlit:componentReady", {apiVersion: 1});
}
