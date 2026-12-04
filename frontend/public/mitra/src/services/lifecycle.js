const publishedGlobals = new Map();

export class Lifecycle {
  constructor() {
    this.controller = new AbortController();
    this.signal = this.controller.signal;
    this.cleanups = new Set();
    this.timeouts = new Set();
    this.frames = new Set();
  }

  add(cleanup) {
    if (this.signal.aborted) cleanup();
    else this.cleanups.add(cleanup);
  }

  bus(eventBus) {
    return {
      on: (name, handler) => {
        if (this.signal.aborted) return;
        const activeHandler = (...args) => {
          if (!this.signal.aborted) handler(...args);
        };
        eventBus.on(name, activeHandler);
        this.add(() => eventBus.off(name, activeHandler));
      },
      emit: (...args) => eventBus.emit(...args),
    };
  }

  publish(name, value) {
    if (this.signal.aborted) return;
    let entry = publishedGlobals.get(name);
    if (!entry) {
      entry = { previous: Object.getOwnPropertyDescriptor(window, name), owners: [] };
      publishedGlobals.set(name, entry);
    }
    entry.owners.push(value);
    window[name] = value;
    this.add(() => {
      const index = entry.owners.indexOf(value);
      const wasCurrent = index === entry.owners.length - 1 && window[name] === value;
      entry.owners.splice(index, 1);
      if (wasCurrent) {
        if (entry.owners.length) window[name] = entry.owners.at(-1);
        else if (entry.previous) Object.defineProperty(window, name, entry.previous);
        else delete window[name];
      }
      if (!entry.owners.length) publishedGlobals.delete(name);
    });
  }

  timeout(callback, delay) {
    if (this.signal.aborted) return;
    const id = setTimeout(() => {
      this.timeouts.delete(id);
      if (!this.signal.aborted) callback();
    }, delay);
    this.timeouts.add(id);
  }

  frame(callback) {
    if (this.signal.aborted) return;
    const id = requestAnimationFrame(() => {
      this.frames.delete(id);
      if (!this.signal.aborted) callback();
    });
    this.frames.add(id);
  }

  dispose() {
    if (this.signal.aborted) return;
    this.controller.abort();
    for (const id of this.timeouts) clearTimeout(id);
    for (const id of this.frames) cancelAnimationFrame(id);
    this.timeouts.clear();
    this.frames.clear();
    for (const cleanup of this.cleanups) cleanup();
    this.cleanups.clear();
  }
}
