import * as THREE from 'three';

const { clamp, damp } = THREE.MathUtils;
const PITCH = [-0.12, 1.15];
const DISTANCE = [1.2, 8];

/** Follows a person, steps in for their face, and stays out of the walls. */
export class FollowCamera {
  constructor(camera, solid) {
    this.camera = camera;
    this.solid = solid;
    this.yaw = this.wantYaw = 0; // direction from the person to the camera
    this.pitch = this.wantPitch = 0.07;
    this.distance = this.wantDistance = 4.3;
    this.shown = this.distance;
    this.bounds = null; // a Box3 the lens never leaves
    this.close = false;
    this.sinceLook = 10;
    this.focus = new THREE.Vector3(0, 1.3, 0);
    this.ray = new THREE.Raycaster();
    this.offset = new THREE.Vector3();
    this.headAt = new THREE.Vector3();
  }

  look(dx, dy) {
    this.wantYaw -= dx * 0.0055;
    this.wantPitch = clamp(this.wantPitch + dy * 0.004, ...PITCH);
    this.sinceLook = 0;
  }

  zoom(factor) {
    this.wantDistance = clamp(this.wantDistance * factor, ...DISTANCE);
  }

  /** Swings round to the person's front. */
  faceFront(heading, side = 0) {
    const target = heading + side;
    this.wantYaw = this.yaw + Math.atan2(Math.sin(target - this.yaw), Math.cos(target - this.yaw));
    this.sinceLook = 0;
  }

  setClose(close, heading) {
    if (close === this.close) return;
    this.close = close;
    if (close) {
      this.faceFront(heading, 0.3);
      this.wantPitch = 0.03;
    } else {
      this.wantPitch = 0.07;
    }
  }

  snap(person) {
    this.focusOn(person, 1);
    this.yaw = this.wantYaw;
  }

  focusOn(person, k) {
    const p = person.object.position;
    if (this.close && person.head) {
      person.head.getWorldPosition(this.headAt);
      this.headAt.y += 0.05;
    } else {
      this.headAt.set(p.x, 1.08, p.z);
    }
    this.focus.lerp(this.headAt, k);
  }

  update(dt, person) {
    this.sinceLook += dt;
    if (person.speed > 0.6 && this.sinceLook > 1.2) {
      // drift in behind while walking, but not when walking towards the camera
      const behind = person.heading + Math.PI;
      const off = Math.atan2(Math.sin(behind - this.wantYaw), Math.cos(behind - this.wantYaw));
      if (Math.abs(off) < 2.4) this.wantYaw += off * (1 - Math.exp(-1.1 * dt));
    }
    this.yaw = damp(this.yaw, this.wantYaw, this.sinceLook < 0.1 ? 22 : 7, dt);
    this.pitch = damp(this.pitch, this.wantPitch, 14, dt);
    const tall = this.camera.aspect < 0.8 ? 1.2 : 1;
    this.distance = damp(this.distance, this.close ? 1.05 * tall : this.wantDistance * tall, 6, dt);
    this.focusOn(person, 1 - Math.exp(-(this.close ? 9 : 14) * dt));

    this.offset.set(Math.sin(this.yaw) * Math.cos(this.pitch), Math.sin(this.pitch), Math.cos(this.yaw) * Math.cos(this.pitch));
    this.ray.set(this.focus, this.offset);
    this.ray.far = this.distance + 0.3;
    const hit = this.ray.intersectObjects(this.solid, false)[0];
    const room = hit ? Math.max(Math.min(0.5, hit.distance - 0.1), hit.distance - 0.3) : this.distance;
    // step in at once, ease back out
    this.shown = room < this.shown ? room : damp(this.shown, room, 5, dt);
    this.camera.position.copy(this.focus).addScaledVector(this.offset, this.shown);
    if (this.bounds) this.camera.position.clamp(this.bounds.min, this.bounds.max);
    this.camera.lookAt(this.focus);
  }
}
