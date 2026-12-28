// Progress and settings live in this browser. Losing them must never stop the game.
const K = 'low-season-1'; let mem = null;
export function loadSave() { if (mem) return mem; try { mem = JSON.parse(localStorage.getItem(K)) || {}; } catch { mem = {}; } const hot = globalThis.claude?.hot?.data; if (hot && hot.save && (hot.save.at || 0) > (mem.at || 0)) mem = hot.save; return mem; }
export function store(p) { mem = { ...loadSave(), ...p, at: Date.now() }; try { localStorage.setItem(K, JSON.stringify(mem)); } catch { /* private mode */ } return mem; }
export function wipe() { const s = loadSave().settings; mem = { settings: s, at: Date.now() }; try { localStorage.setItem(K, JSON.stringify(mem)); } catch { /* private mode */ } }
try { globalThis.claude?.hot?.snapshot?.(() => ({ save: loadSave() })); } catch { /* not running inside a viewer */ }
