"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {WatchlistStore, STORAGE_KEY, LIMIT} = require("../ui/watchlist_component/watchlist.js");

function memoryStorage(initial) {
    const values = new Map(initial === undefined ? [] : [[STORAGE_KEY, initial]]);
    return {getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value)};
}

test("adds, removes, and restores only tickers in a new instance", () => {
    const storage = memoryStorage();
    const store = new WatchlistStore(storage);
    assert.equal(store.toggle("TCS.NS"), true);
    assert.equal(storage.getItem(STORAGE_KEY), '["TCS.NS"]');
    assert.deepEqual(new WatchlistStore(storage).symbols, ["TCS.NS"]);
    store.remove("TCS.NS");
    assert.deepEqual(new WatchlistStore(storage).symbols, []);
});

test("deduplicates the stored list and toggles the same ticker off", () => {
    const storage = memoryStorage('["TCS.NS","tcs.ns","TCS.NS",false,"bad"]');
    const store = new WatchlistStore(storage);
    assert.deepEqual(store.symbols, ["TCS.NS"]);
    assert.equal(store.toggle("TCS.NS"), true);
    assert.deepEqual(store.symbols, []);
});

test("enforces the limit and lets a removal free a slot", () => {
    const store = new WatchlistStore(memoryStorage());
    for (let i = 0; i < LIMIT; i++) assert.equal(store.toggle(`STOCK${i}.NS`), true);
    assert.equal(store.toggle("SBIN.NS"), false);
    assert.equal(store.symbols.length, LIMIT);
    store.remove("STOCK0.NS");
    assert.equal(store.toggle("SBIN.NS"), true);
    assert.equal(store.symbols.length, LIMIT);
});

test("handles blocked reads and writes with in-memory values", () => {
    const blocked = {getItem: () => { throw Error("Blocked"); }};
    const store = new WatchlistStore(blocked, ["SBIN.NS"]);
    assert.equal(store.persistent, false);
    assert.equal(store.toggle("TCS.NS"), true);
    assert.deepEqual(store.symbols, ["SBIN.NS", "TCS.NS"]);
    const quota = {getItem: () => '["SBIN.NS"]', setItem: () => { throw Error("Quota"); }};
    const withQuota = new WatchlistStore(quota);
    assert.equal(withQuota.persistent, false);
    withQuota.remove("SBIN.NS");
    assert.deepEqual(withQuota.symbols, []);
    assert.deepEqual(new WatchlistStore(quota, withQuota.symbols).symbols, []);
});
