'use strict';

/* ─────────────────────────────────────────────
   FUSION BRIDGE
   
   HTML → Python:
     adsk.fusionSendData(action, jsonString)   ← asynchronní v Qt browseru
     → PaletteHTMLEventHandler.notify()
   
   Python → HTML:
     palette.sendInfoToHTML(response_type, jsonString)
     → window.fusionJavaScriptHandler.handle(response_type, jsonString)
───────────────────────────────────────────── */
const Fusion = {

    /**
     * Pošle akci do Pythonu.
     * adsk je injektován Fusionem asynchronně — volej až po Fusion.ready().
     */
    send(action, payload = {}) {
        if (typeof adsk === 'undefined') {
            console.warn('[Fusion] adsk není dostupný, akce ignorována:', action);
            return;
        }
        adsk.fusionSendData(action, JSON.stringify(payload));
    },

    /**
     * Registruje handlery pro zprávy příchozí z Pythonu.
     * Musí být zavoláno CO NEJDŘÍVE — ještě před prvním sendInfoToHTML z Pythonu.
     *
     * @param {Object} handlers - { delta(data), confirm(data), error(data), ... }
     */
    onReceive(handlers) {
        window.fusionJavaScriptHandler = {
            handle(action, dataStr) {
                try {
                    const data = typeof dataStr === 'string' ? JSON.parse(dataStr) : dataStr;
                    const fn = handlers[action];
                    if (fn) {
                        fn(data);
                    } else {
                        console.warn('[Fusion] Neznámá akce:', action, data);
                    }
                } catch (e) {
                    console.error('[Fusion] handle error:', action, e, dataStr);
                }
            }
        };
    },

    /**
     * Počká dokud Fusion neinjektuje objekt `adsk`, pak zavolá callback.
     * Použij pro první Fusion.send('init') při načtení stránky.
     * 
     * @param {Function} callback  - co spustit jakmile je adsk dostupný
     * @param {number}   interval  - ms mezi pokusy (default 50)
     * @param {number}   timeout   - maximální čekání v ms (default 10000)
     */
    ready(callback, interval = 50, timeout = 10000) {
        const start = Date.now();
        const poll = () => {
            if (typeof adsk !== 'undefined') {
                callback();
            } else if (Date.now() - start < timeout) {
                setTimeout(poll, interval);
            } else {
                console.error('[Fusion] adsk nedostupný po', timeout, 'ms — není toto Fusion paleta?');
            }
        };
        poll();
    }
};

/* ─────────────────────────────────────────────
   DOM HELPERS
───────────────────────────────────────────── */
function $id(id) { return document.getElementById(id); }

/* ─────────────────────────────────────────────
   STATUS BAR
───────────────────────────────────────────── */
function setStatus(el, msg, type = 'idle') {
    el.textContent = msg;
    el.dataset.type = type;
}

/* ─────────────────────────────────────────────
   TREE STATE
───────────────────────────────────────────── */
class TreeState {
    constructor() {
        this.items    = {};
        this.expanded = new Set();
        this.selected = new Set();
        this.loading  = new Set();
    }

    merge(newItems) { Object.assign(this.items, newItems); }

    toggleExpand(id) { this.expanded.has(id) ? this.expanded.delete(id) : this.expanded.add(id); }
    toggleSelect(id) { this.selected.has(id) ? this.selected.delete(id) : this.selected.add(id); }
    isExpanded(id)   { return this.expanded.has(id); }
    isSelected(id)   { return this.selected.has(id); }
    isLoading(id)    { return this.loading.has(id); }
}