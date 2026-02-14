const DB_NAME = "japa-voice-counter";
const DB_VERSION = 1;
const STATE_STORE = "runtime";
const SESSION_STORE = "sessions";

function openDb() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);

    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STATE_STORE)) {
        db.createObjectStore(STATE_STORE);
      }
      if (!db.objectStoreNames.contains(SESSION_STORE)) {
        db.createObjectStore(SESSION_STORE, { keyPath: "id" });
      }
    };

    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function withStore(storeName, mode, runner) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeName, mode);
    const store = tx.objectStore(storeName);
    const result = runner(store);

    tx.oncomplete = () => {
      db.close();
      resolve(result?.result ?? result);
    };
    tx.onerror = () => {
      db.close();
      reject(tx.error);
    };
  });
}

export async function saveRuntimeState(snapshot) {
  await withStore(STATE_STORE, "readwrite", (store) => store.put(snapshot, "state"));
}

export async function loadRuntimeState() {
  return withStore(STATE_STORE, "readonly", (store) => {
    const req = store.get("state");
    return req;
  });
}

export async function saveSession(session) {
  await withStore(SESSION_STORE, "readwrite", (store) => store.put(session));
}

export async function loadSessions() {
  return withStore(SESSION_STORE, "readonly", (store) => {
    const req = store.getAll();
    return req;
  });
}