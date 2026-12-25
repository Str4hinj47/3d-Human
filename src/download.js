// Every file of the game comes through here. The game needs some 170 of them; asked for all at once, a server or a
// proxy on the way may turn some down or cut them short, so only a few are on their way at a time and a failed one is
// asked for again.

const AT_ONCE = 6;
const WAITS = [400, 1000, 2500, 5000, 8000]; // ms before each new try
const STALL = 20000; // ms without a single byte

const queue = [];
let busy = 0;

function next() {
  if (busy >= AT_ONCE || !queue.length) return;
  // the first that matters; sounds are for when nothing else is waiting
  const i = Math.max(0, queue.findIndex((q) => !q.later));
  const [{ url, onProgress, done, failed }] = queue.splice(i, 1);
  busy++;
  tries(url, onProgress).then(done, failed).finally(() => {
    busy--;
    next();
  });
}

async function tries(url, onProgress) {
  for (let i = 0; ; i++) {
    try {
      return await once(url, onProgress, i > 0);
    } catch (error) {
      if (error.final || i >= WAITS.length) throw new Error(`${url.split('/').slice(-2).join('/')}: ${error.message}`, { cause: error });
      await new Promise((r) => setTimeout(r, WAITS[i] * (0.8 + Math.random() * 0.4)));
    }
  }
}

async function once(url, onProgress, again) {
  const stop = new AbortController();
  let timer;
  const alive = () => {
    clearTimeout(timer);
    timer = setTimeout(() => stop.abort(new Error('the server went silent')), STALL);
  };
  alive();
  try {
    const response = await fetch(url, { signal: stop.signal, cache: again ? 'reload' : 'default' });
    // a development server answers with the page itself when a file does not exist
    const missing = response.status === 404 || response.headers.get('content-type')?.includes('text/html');
    if (missing && response.ok) throw new Error('the server sent a page instead of the file');
    if (!response.ok) throw Object.assign(new Error(`HTTP ${response.status}`), { final: missing });
    const size = response.headers.get('content-encoding') ? 0 : Number(response.headers.get('content-length'));
    const chunks = [];
    let loaded = 0;
    for (const reader = response.body.getReader(); ; ) {
      const { done, value } = await reader.read();
      if (done) break;
      alive();
      chunks.push(value);
      loaded += value.length;
      onProgress?.({ loaded, total: size });
    }
    if (!loaded || (size && loaded !== size)) throw new Error('the download was cut off');
    return new Blob(chunks, { type: response.headers.get('content-type') ?? '' });
  } finally {
    clearTimeout(timer);
  }
}

/** The file as a Blob. `later`: only when nothing more important is waiting. */
export const download = (url, { onProgress, later = false } = {}) =>
  new Promise((done, failed) => {
    queue.push({ url, onProgress, later, done, failed });
    next();
  });

export const json = async (url) => JSON.parse(await (await download(url)).text());

/** Like `loader.loadAsync(url)` of any three.js loader, for files that do not refer to others. */
export async function loadWith(loader, url, onProgress) {
  const local = URL.createObjectURL(await download(url, { onProgress }));
  try {
    return await loader.loadAsync(local);
  } catch (error) {
    throw new Error(`${url.split('/').slice(-2).join('/')} could not be read: ${error?.message ?? 'broken picture'}`, { cause: error });
  } finally {
    URL.revokeObjectURL(local);
  }
}
