import * as THREE from 'three';
import { clone } from 'three/addons/utils/SkeletonUtils.js';
import { dressPerson } from '../materials.js';
import { loadWith } from '../download.js';

// The people of the king's city and of the towns: they stand and talk, or walk up and down a street. Light copies of
// the loft's four people. They still wear their modern clothes: the old-fashioned ones come once the castle is finished.

const PEOPLE = ['ada', 'bo', 'bruce', 'taro'];
const PACE = 1.25;
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

export class Folk {
  constructor(scene, king, world, wanderer) {
    Object.assign(this, { scene, king, world, wanderer });
    this.all = [];
    this.turn = 0;
  }

  async load(loader, base, extra = []) {
    const files = await Promise.all(PEOPLE.map((n) => loadWith(loader, `${base}king/${n}.person`)));
    const { folk, stroll } = this.king.spots;
    // the king's city first, as before (in the castle's own metres); `extra` are the towns' own people and the
    // capital's outer ward, given in the app's metres as {stand: [x, z], face} or {walk: [x0, z0, x1, z1]}
    const places = [
      ...folk.slice(0, 10).map(([x, z]) => ({ stand: [x, z], local: true })),
      ...stroll.slice(0, 5).map(([x0, z0, x1, z1]) => ({ walk: [x0, z0, x1, z1], local: true })),
      ...extra,
    ];
    const out = (place, [x, z]) => (place.local ? this.king.out(x, 0, z) : new THREE.Vector3(x, 0, z));
    files.forEach((f) => {
      dressPerson(f.scene);
      f.scene.traverse((o) => o.isMesh && this.wanderer(o.material));
    });
    places.forEach((place, i) => {
      const { scene, animations } = files[i % files.length];
      const object = clone(scene);
      object.traverse((o) => {
        if (!o.isMesh) return;
        o.frustumCulled = false;
        o.castShadow = false;
        o.receiveShadow = true;
      });
      const mixer = new THREE.AnimationMixer(object);
      const act = (name) => mixer.clipAction(animations.find((c) => c.name === name));
      const walks = !!place.walk;
      const standing = act(i < 5 ? 'talk' : i % 2 ? 'look' : 'idle');
      const walking = act('walk');
      (walks ? walking : standing).play();
      mixer.setTime(i * 1.7);
      const man = { object, mixer, walks, back: false, owed: 0, a: out(place, walks ? place.walk.slice(0, 2) : place.stand), b: walks && out(place, place.walk.slice(2)) };
      object.position.copy(man.a);
      if (walks) object.position.lerp(man.b, ((i * 37) % 100) / 100);
      else if (place.face !== undefined) object.rotation.y = place.face;
      else if (place.local) {
        // those in the square turn to the middle of it, where the others are
        const [cx, cz] = i < 5 ? [0, 192] : [place.stand[0] + Math.sin(i), place.stand[1] + Math.cos(i)];
        object.rotation.y = Math.atan2(cx - place.stand[0], cz - place.stand[1]);
      }
      object.position.y = this.world.height(object.position.x, object.position.z, place.local ? this.king.out(0, 1, 0).y : 0);
      object.visible = false;
      this.scene.add(object);
      this.all.push(man);
    });
  }

  update(dt, eye) {
    this.turn++;
    this.all.forEach((m, i) => {
      const { object: o } = m;
      const away = o.position.distanceTo(eye);
      m.owed += dt;
      const every = away < 25 ? 1 : away < 60 ? 2 : 6;
      if (this.turn % every !== i % every) return;
      const step = Math.min(0.2, m.owed);
      m.owed = 0;
      o.visible = away < 90;
      if (m.walks) {
        const to = m.back ? m.a : m.b;
        const dx = to.x - o.position.x;
        const dz = to.z - o.position.z;
        const d = Math.hypot(dx, dz);
        if (d < 0.5) m.back = !m.back;
        else {
          const off = wrap(Math.atan2(dx, dz) - o.rotation.y);
          o.rotation.y += off * (1 - Math.exp(-4 * step));
          o.position.x += Math.sin(o.rotation.y) * PACE * step;
          o.position.z += Math.cos(o.rotation.y) * PACE * step;
          this.world.collide(o.position, 0.3);
          o.position.y = this.world.height(o.position.x, o.position.z, o.position.y);
        }
      }
      if (o.visible) m.mixer.update(step);
    });
  }
}
