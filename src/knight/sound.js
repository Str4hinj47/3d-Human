// Short CC0 recordings, played at a random one of each kind and slightly out of tune so no two are alike.

import { download } from '../download.js';

const COUNT = { clash: 8, shield: 7, metal: 11, hit: 4, step: 4, chain: 3, swing: 4, grunt: 6, yell: 5, die: 8, bell: 3, thump: 1, wind: 1, fire: 1, draw: 4, nock: 3, loose: 4, pass: 3, quiver: 4, hoof: 12, hoofrun: 12, hoofstone: 9, hoofstonerun: 6, hoofwood: 6, whinny: 2, snort: 5 };
const BASE = `${import.meta.env.BASE_URL}castle/sound/`;

export class Sound {
  constructor(camera) {
    this.camera = camera; // where the listener is
    this.buffers = {};
    this.on = localStorage.getItem('sound') !== 'off';
    this.files = Object.entries(COUNT).flatMap(([name, n]) =>
      Array.from({ length: n }, (_, i) => ({
        name,
        bytes: download(`${BASE}${name}${i}.mp3`, { later: true }).then((b) => b.arrayBuffer()).catch(() => null),
      })),
    );
  }

  /** Browsers only allow sound after a click; call this from one. */
  async wake() {
    if (this.context) return this.context.resume();
    const c = (this.context = new AudioContext());
    this.out = c.createGain();
    this.out.gain.value = this.on ? 0.9 : 0;
    this.out.connect(c.createDynamicsCompressor()).connect(c.destination);
    // stone walls: a short, dull echo
    const echo = c.createConvolver();
    const tail = c.createBuffer(2, c.sampleRate * 1.1, c.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = tail.getChannelData(ch);
      let low = 0;
      for (let i = 0; i < d.length; i++) {
        low += (Math.random() * 2 - 1 - low) * 0.3;
        d[i] = i < c.sampleRate * 0.018 ? 0 : low * Math.exp(-i / (c.sampleRate * 0.2));
      }
    }
    echo.buffer = tail;
    this.wet = c.createGain();
    this.wet.gain.value = 0.35;
    this.wet.connect(echo).connect(this.out);
    await Promise.all(
      this.files.map(async ({ name, bytes }) => {
        const data = await bytes;
        try {
          if (data) (this.buffers[name] ??= []).push(await c.decodeAudioData(data));
        } catch {
          // one missing sound is no reason to stop
        }
      }),
    );
    this.wind = this.loop('wind', 0.5);
    this.fire = this.loop('fire', 0);
  }

  loop(name, gain) {
    if (!this.buffers[name]) return null;
    const s = this.context.createBufferSource();
    s.buffer = this.buffers[name][0];
    s.loop = true;
    const g = this.context.createGain();
    g.gain.value = gain;
    s.connect(g).connect(this.out);
    s.start();
    return g;
  }

  /** Within stone walls or out in the wind. */
  place(within) {
    if (!this.wind || within === this.within) return;
    this.within = within;
    this.wet.gain.setTargetAtTime(within ? 0.35 : 0.04, this.context.currentTime, 0.4);
    this.wind.gain.setTargetAtTime(within ? 0.5 : 0.85, this.context.currentTime, 0.6);
  }

  /** The fires crackle louder close by. */
  near(fires) {
    if (!this.fire) return;
    const d = Math.min(...fires.map((f) => f.distanceTo(this.camera.position)));
    this.fire.gain.value = Math.min(0.9, 2.2 / Math.max(1, d) ** 1.2);
  }

  mute(off) {
    this.on = !off;
    localStorage.setItem('sound', off ? 'off' : 'on');
    this.out?.gain.setTargetAtTime(off ? 0 : 0.9, this.context.currentTime, 0.03);
  }

  /** Two notes through the teeth, made here: there is no recording of it. */
  whistle() {
    const c = this.context;
    if (c?.state !== 'running') return;
    const t = c.currentTime;
    const o = c.createOscillator();
    const g = c.createGain();
    for (const [when, pitch] of [[0, 1500], [0.13, 2350], [0.3, 2300], [0.36, 1750], [0.44, 2500], [0.85, 1900]]) o.frequency.linearRampToValueAtTime(pitch, t + when + 0.001);
    g.gain.setValueAtTime(0, t);
    for (const [when, loud] of [[0.04, 0.1], [0.28, 0.1], [0.33, 0], [0.39, 0.12], [0.75, 0.09], [0.88, 0]]) g.gain.linearRampToValueAtTime(loud, t + when);
    o.connect(g).connect(this.out);
    g.connect(this.wet);
    o.start(t);
    o.stop(t + 0.9);
  }

  play(name, { at, gain = 1, rate = 1, spread = 0.08 } = {}) {
    const list = this.buffers[name];
    const c = this.context;
    if (!list || c.state !== 'running') return;
    let i = Math.floor(Math.random() * list.length);
    if (i === list.last) i = (i + 1) % list.length;
    list.last = i;
    const s = c.createBufferSource();
    s.buffer = list[i];
    s.playbackRate.value = rate * (1 + (Math.random() * 2 - 1) * spread);
    const g = c.createGain();
    const pan = c.createStereoPanner();
    if (at) {
      const v = at.clone().applyMatrix4(this.camera.matrixWorldInverse);
      const d = v.length();
      pan.pan.value = Math.max(-0.7, Math.min(0.7, v.x / Math.max(2, d)));
      gain *= Math.min(1, 4.5 / Math.max(1, d));
    }
    g.gain.value = gain;
    s.connect(g).connect(pan);
    pan.connect(this.out);
    pan.connect(this.wet);
    s.start();
    return s;
  }
}
